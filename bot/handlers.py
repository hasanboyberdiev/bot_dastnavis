from pathlib import Path
import secrets

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardMarkup, Message
from asgiref.sync import sync_to_async
from django.conf import settings
from django.db.models import Sum

from dastnavis.models import BotUser, HandwritingFont, MandatoryChannel
from dastnavis.services.extractor import extract_text_from_file
from dastnavis.services.renderer import render_handwritten_pages, safe_font_stem

from .keyboards import (
    admin_menu_keyboard,
    doc_setup_keyboard,
    fonts_picker_keyboard,
    main_reply_keyboard,
    make_inline_btn,
    sub_gate_keyboard,
    webapp_inline_keyboard,
)

router = Router()


class AdminStates(StatesGroup):
    waiting_font_file = State()
    waiting_font_name = State()
    waiting_ch_id = State()
    waiting_ch_link = State()
    waiting_ch_title = State()
    waiting_broadcast = State()


def _is_admin(user_id: int) -> bool:
    return user_id in settings.ADMIN_IDS


@sync_to_async
def _upsert_user(user_id: int, full_name: str, username: str | None) -> BotUser:
    user, _ = BotUser.objects.update_or_create(
        user_id=user_id,
        defaults={"full_name": (full_name or "User")[:180], "username": username},
    )
    return user


@sync_to_async
def _get_user(user_id: int) -> BotUser | None:
    return BotUser.objects.select_related("font").filter(user_id=user_id).first()


@sync_to_async
def _save_user_settings(user_id: int, font_id: int | None, paper: str, ink: str, size: str, fmt: str, inc_doc: bool = False) -> None:
    u = BotUser.objects.filter(user_id=user_id).first()
    if not u:
        return
    u.font_id = font_id if font_id and HandwritingFont.objects.filter(id=font_id).exists() else None
    u.paper_style = paper
    u.ink_color = ink
    u.font_size = size
    u.output_format = fmt
    if inc_doc:
        u.docs_count += 1
    u.save()


@sync_to_async
def _list_fonts() -> list[dict]:
    return [{"id": f.id, "name": f.name, "path": str(f.file_path) if f.file_path else ""} for f in HandwritingFont.objects.all()]


@sync_to_async
def _get_font_info(font_id: int | None) -> tuple[str, str | None]:
    if not font_id:
        return "Стандартӣ", None
    f = HandwritingFont.objects.filter(id=font_id).first()
    if not f or not f.file_path:
        return "Стандартӣ", None
    return f.name, str(f.file_path)


@sync_to_async
def _add_font(name: str, filename: str) -> HandwritingFont:
    return HandwritingFont.objects.create(name=name[:50], filename=filename)


@sync_to_async
def _del_font(font_id: int) -> None:
    f = HandwritingFont.objects.filter(id=font_id).first()
    if f:
        fp = f.file_path
        if fp:
            fp.unlink(missing_ok=True)
        f.delete()


@sync_to_async
def _list_channels() -> list[dict]:
    return [{"id": c.id, "chat_id": c.chat_id, "title": c.title, "invite_link": c.invite_link} for c in MandatoryChannel.objects.all()]


@sync_to_async
def _add_channel(chat_id: str, title: str, invite_link: str) -> None:
    MandatoryChannel.objects.update_or_create(
        chat_id=chat_id,
        defaults={"title": title[:50], "invite_link": invite_link},
    )


@sync_to_async
def _del_channel(ch_id: int) -> None:
    MandatoryChannel.objects.filter(id=ch_id).delete()


@sync_to_async
def _get_stats() -> dict:
    return {
        "users": BotUser.objects.count(),
        "docs": BotUser.objects.aggregate(s=Sum("docs_count"))["s"] or 0,
        "fonts": HandwritingFont.objects.count(),
        "channels": MandatoryChannel.objects.count(),
    }


@sync_to_async
def _all_user_ids() -> list[int]:
    return list(BotUser.objects.values_list("user_id", flat=True))


def _adm_back_kb(extra_rows: list[list] | None = None) -> InlineKeyboardMarkup:
    rows = list(extra_rows or [])
    rows.append([make_inline_btn("⬅️ Бозгашт ба панел", callback_data="adm_back", style="primary")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _missing_channels(bot: Bot, user_id: int) -> list[dict]:
    if _is_admin(user_id):
        return []
    channels = await _list_channels()
    missing: list[dict] = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch["chat_id"], user_id)
            if member.status in ("left", "kicked"):
                missing.append(ch)
        except Exception:
            continue
    return missing


async def _ensure_sub(bot: Bot, msg_or_cb: Message | CallbackQuery) -> bool:
    uid = msg_or_cb.from_user.id
    missing = await _missing_channels(bot, uid)
    if not missing:
        return True
    text = (
        "🔒 <b>Барои истифодаи бот, аввал ба каналҳои зерин обуна шавед:</b>\n\n"
        "Баъд тугмаи сабзи <b>«✅ Тасдиқ кардан»</b>-ро пахш кунед."
    )
    kb = sub_gate_keyboard(missing)
    if isinstance(msg_or_cb, CallbackQuery):
        await msg_or_cb.message.answer(text, reply_markup=kb)
        await msg_or_cb.answer()
    else:
        await msg_or_cb.answer(text, reply_markup=kb)
    return False


async def _show_setup_card(message: Message, state: FSMContext, user: BotUser) -> None:
    data = await state.get_data()
    font_id = data.get("font_id", user.font_id)
    paper = data.get("paper", user.paper_style or "lined")
    ink = data.get("ink", user.ink_color or "blue")
    size = data.get("size", user.font_size or "medium")
    fmt = data.get("fmt", user.output_format or "image")

    font_label, _ = await _get_font_info(font_id)
    await state.update_data(font_id=font_id, paper=paper, ink=ink, size=size, fmt=fmt)

    text_preview = (data.get("doc_text") or "")[:120].replace("<", "&lt;").replace(">", "&gt;")
    await message.answer(
        f"⚙️ <b>Танзимоти дастнавис:</b>\n\n"
        f"<i>{text_preview}{'...' if len(data.get('doc_text', '')) > 120 else ''}</i>\n\n"
        "Ҳуруф, варақ, ранги қалам ва форматро интихоб карда, тугмаи сабзро пахш кунед:",
        reply_markup=doc_setup_keyboard(font_label, paper, ink, size, fmt),
    )


@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await _upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    if not await _ensure_sub(bot, message):
        return
    await message.answer(
        "✍️ <b>Хуш омадед ба боти Дастнавис!</b>\n\n"
        "Матн нависед ё файли <b>.pdf</b>, <b>.docx</b>, <b>.txt</b> фиристед — ман онро ба дастнависи зебо табдил медиҳам.",
        reply_markup=main_reply_keyboard(_is_admin(message.from_user.id)),
    )


@router.callback_query(F.data == "check_sub")
async def cb_check_sub(cb: CallbackQuery, bot: Bot) -> None:
    missing = await _missing_channels(bot, cb.from_user.id)
    if missing:
        await cb.answer("Ҳанӯз ба ҳамаи каналҳо обуна нашудаед!", show_alert=True)
        return
    await cb.message.delete()
    await cb.message.answer(
        "✅ <b>Обуна тасдиқ шуд!</b>\nМатн ё файли худро фиристед.",
        reply_markup=main_reply_keyboard(_is_admin(cb.from_user.id)),
    )
    await cb.answer()


@router.message(F.text == "✍️ Сохтани дастнавис")
async def btn_create(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await _ensure_sub(bot, message):
        return
    await message.answer("📝 <b>Матни худро нависед</b> ё файли <b>.pdf</b>, <b>.docx</b>, <b>.txt</b> фиристед:")


@router.message(F.text == "🌐 Барномаи Web App")
async def btn_webapp(message: Message, bot: Bot) -> None:
    if not await _ensure_sub(bot, message):
        return
    wkb = webapp_inline_keyboard()
    if wkb:
        await message.answer("🌐 <b>Барои кушодани Web App тугмаи зеринро пахш кунед:</b>", reply_markup=wkb)


@router.message(F.text == "ℹ️ Кӯмак")
async def btn_help(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>Дастури истифода:</b>\n\n"
        "1. Ба бот матн нависед ё ҳуҷҷати <b>.pdf / .docx / .txt</b> фиристед.\n"
        "2. Дар корти танзимот <b>ҳуруф, варақ, ранги қалам, андоза</b> ва <b>формат</b>-ро интихоб кунед.\n"
        "3. Тугмаи <b>«✨ Сохтани дастнавис»</b>-ро пахш кунед.\n\n"
        "💡 Ҳамаи ҳуруфҳо ва каналҳо бо Web App якхелаанд!"
    )


@router.message(Command("admin"))
@router.message(F.text == "🛠 Панели админ")
async def cmd_admin(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer("🛠 <b>Панели идоракунии админ:</b>", reply_markup=admin_menu_keyboard())


@router.callback_query(F.data == "adm_back")
async def cb_adm_back(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("Дастрасӣ нест!", show_alert=True)
        return
    await state.clear()
    await cb.message.edit_text("🛠 <b>Панели идоракунии админ:</b>", reply_markup=admin_menu_keyboard())
    await cb.answer()


@router.callback_query(F.data == "adm_stats")
async def cb_adm_stats(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer("Дастрасӣ нест!", show_alert=True)
        return
    s = await _get_stats()
    await cb.message.edit_text(
        f"📊 <b>Омори бот ва Web App:</b>\n\n"
        f"👥 Корбарон: <b>{s['users']}</b>\n"
        f"📄 Дастнависҳо: <b>{s['docs']}</b>\n"
        f"🔤 Ҳуруфҳо: <b>{s['fonts']}</b>\n"
        f"📢 Каналҳо: <b>{s['channels']}</b>",
        reply_markup=_adm_back_kb(),
    )
    await cb.answer()


@router.callback_query(F.data == "adm_add_font")
async def cb_adm_add_font(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return
    await state.set_state(AdminStates.waiting_font_file)
    await cb.message.edit_text(
        "🔤 Файли ҳуруф (<b>.ttf</b> ё <b>.otf</b>)-ро ҳамчун файл фиристед:",
        reply_markup=_adm_back_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_font_file, F.document)
async def msg_adm_font_file(message: Message, bot: Bot, state: FSMContext) -> None:
    doc = message.document
    ext = Path(doc.file_name or "").suffix.lower()
    if ext not in (".ttf", ".otf"):
        await message.answer("❌ Танҳо файли .ttf ё .otf қабул мешавад.")
        return
    safe = f"{secrets.token_hex(4)}_{safe_font_stem(Path(doc.file_name).stem)}{ext}"
    dest = settings.FONTS_DIR / safe
    await bot.download(doc, destination=dest)
    await state.update_data(new_font_file=safe, new_font_default_name=Path(doc.file_name).stem)
    await state.set_state(AdminStates.waiting_font_name)
    await message.answer("✍️ Номи ҳуруфро нависед (масалан: <b>Дастнавис 1</b>):")


@router.message(AdminStates.waiting_font_name, F.text)
async def msg_adm_font_name(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    name = message.text.strip() or data.get("new_font_default_name", "Font")
    await _add_font(name, data["new_font_file"])
    await state.clear()
    await message.answer(
        f"✅ Ҳуруфи <b>{name}</b> илова шуд! (Дар бот ва Web App дастрас аст)",
        reply_markup=_adm_back_kb(),
    )


@router.callback_query(F.data == "adm_list_fonts")
async def cb_adm_list_fonts(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return
    fonts = await _list_fonts()
    if not fonts:
        await cb.message.edit_text("Ҳанӯз ҳуруф илова нашудааст.", reply_markup=_adm_back_kb())
        await cb.answer()
        return
    rows = [[make_inline_btn(f"🗑 {f['name']}", callback_data=f"adm_del_font:{f['id']}", style="danger")] for f in fonts]
    await cb.message.edit_text("Ҳуруфро барои нест кардан интихоб кунед:", reply_markup=_adm_back_kb(rows))
    await cb.answer()


@router.callback_query(F.data.startswith("adm_del_font:"))
async def cb_adm_del_font(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return
    fid = int(cb.data.split(":", 1)[1])
    await _del_font(fid)
    await cb.message.edit_text("✅ Ҳуруф нест карда шуд.", reply_markup=_adm_back_kb())
    await cb.answer()


@router.callback_query(F.data == "adm_add_ch")
async def cb_adm_add_ch(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return
    await state.set_state(AdminStates.waiting_ch_id)
    await cb.message.edit_text(
        "📢 <b>@username</b> ё ID-и каналро нависед (масалан: <code>@my_channel</code>):",
        reply_markup=_adm_back_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_ch_id, F.text)
async def msg_adm_ch_id(message: Message, state: FSMContext) -> None:
    cid = message.text.strip()
    if not (cid.startswith("@") or cid.lstrip("-").isdigit()):
        await message.answer("❌ Формати нодуруст. <code>@username</code> ё <code>-100...</code> ворид кунед.")
        return
    await state.update_data(ch_id=cid)
    await state.set_state(AdminStates.waiting_ch_link)
    await message.answer("🔗 Пайванди каналро фиристед (<code>https://t.me/...</code>):")


@router.message(AdminStates.waiting_ch_link, F.text)
async def msg_adm_ch_link(message: Message, state: FSMContext) -> None:
    link = message.text.strip()
    if not (link.startswith("https://t.me/") or link.startswith("http://t.me/")):
        await message.answer("❌ Пайванд бояд бо <code>https://t.me/</code> оғоз шавад.")
        return
    await state.update_data(ch_link=link)
    await state.set_state(AdminStates.waiting_ch_title)
    await message.answer("🏷 Номи тугмаро нависед (масалан: <b>Канали мо</b>):")


@router.message(AdminStates.waiting_ch_title, F.text)
async def msg_adm_ch_title(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await _add_channel(data["ch_id"], message.text.strip(), data["ch_link"])
    await state.clear()
    await message.answer("✅ Канали обунаи ҳатмӣ илова шуд!", reply_markup=_adm_back_kb())


@router.callback_query(F.data == "adm_list_ch")
async def cb_adm_list_ch(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return
    channels = await _list_channels()
    if not channels:
        await cb.message.edit_text("Канали обунаи ҳатмӣ нест.", reply_markup=_adm_back_kb())
        await cb.answer()
        return
    rows = [[make_inline_btn(f"🗑 {c['title']}", callback_data=f"adm_del_ch:{c['id']}", style="danger")] for c in channels]
    await cb.message.edit_text("Каналро барои нест кардан интихоб кунед:", reply_markup=_adm_back_kb(rows))
    await cb.answer()


@router.callback_query(F.data.startswith("adm_del_ch:"))
async def cb_adm_del_ch(cb: CallbackQuery) -> None:
    if not _is_admin(cb.from_user.id):
        return
    cid = int(cb.data.split(":", 1)[1])
    await _del_channel(cid)
    await cb.message.edit_text("✅ Канал нест карда шуд.", reply_markup=_adm_back_kb())
    await cb.answer()


@router.callback_query(F.data == "adm_broadcast")
async def cb_adm_broadcast(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        return
    await state.set_state(AdminStates.waiting_broadcast)
    await cb.message.edit_text(
        "📣 Паёмеро ки ба ҳамаи корбарон фиристодан мехоҳед, нависед ё равон кунед:",
        reply_markup=_adm_back_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_broadcast)
async def msg_adm_broadcast(message: Message, state: FSMContext) -> None:
    await state.clear()
    uids = await _all_user_ids()
    ok = 0
    for uid in uids:
        try:
            await message.copy_to(uid)
            ok += 1
        except Exception:
            pass
    await message.answer(
        f"✅ Паём ба <b>{ok}</b> аз <b>{len(uids)}</b> корбар фиристода шуд.",
        reply_markup=_adm_back_kb(),
    )


@router.message(F.document)
async def handle_document(message: Message, bot: Bot, state: FSMContext) -> None:
    if not await _ensure_sub(bot, message):
        return
    doc = message.document
    ext = Path(doc.file_name or "").suffix.lower()
    if ext not in (".pdf", ".docx", ".txt"):
        await message.answer("❌ Танҳо файлҳои <b>.pdf</b>, <b>.docx</b> ё <b>.txt</b> қабул карда мешаванд.")
        return

    tmp_in = settings.TEMP_DIR / f"in_{message.from_user.id}_{secrets.token_hex(4)}{ext}"
    await bot.download(doc, destination=tmp_in)
    try:
        text = await sync_to_async(extract_text_from_file)(tmp_in)
    finally:
        tmp_in.unlink(missing_ok=True)

    if not text:
        await message.answer("❌ Аз ин файл матн ёфт нашуд.")
        return

    user = await _upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    await state.update_data(doc_text=text)
    await _show_setup_card(message, state, user)


@router.message(F.text)
async def handle_text(message: Message, bot: Bot, state: FSMContext) -> None:
    if message.text.startswith("/"):
        return
    if not await _ensure_sub(bot, message):
        return
    user = await _upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    await state.update_data(doc_text=message.text.strip())
    await _show_setup_card(message, state, user)


@router.callback_query(F.data == "doc_pick:font")
async def cb_pick_font(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    fonts = await _list_fonts()
    await cb.message.edit_text(
        "🔤 <b>Ҳуруфро интихоб кунед:</b>",
        reply_markup=fonts_picker_keyboard(fonts, data.get("font_id")),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("doc_set_font:"))
async def cb_set_font(cb: CallbackQuery, state: FSMContext) -> None:
    fid = int(cb.data.split(":", 1)[1])
    await state.update_data(font_id=fid or None)
    data = await state.get_data()
    font_label, _ = await _get_font_info(data.get("font_id"))
    await cb.message.edit_reply_markup(
        reply_markup=doc_setup_keyboard(
            font_label, data.get("paper", "lined"), data.get("ink", "blue"), data.get("size", "medium"), data.get("fmt", "image")
        )
    )
    await cb.answer(f"Ҳуруф: {font_label}")


@router.callback_query(F.data == "doc_back")
async def cb_doc_back(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    font_label, _ = await _get_font_info(data.get("font_id"))
    await cb.message.edit_text(
        "⚙️ <b>Танзимоти дастнавис:</b>",
        reply_markup=doc_setup_keyboard(
            font_label, data.get("paper", "lined"), data.get("ink", "blue"), data.get("size", "medium"), data.get("fmt", "image")
        ),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("doc_cycle:"))
async def cb_doc_cycle(cb: CallbackQuery, state: FSMContext) -> None:
    field = cb.data.split(":", 1)[1]
    data = await state.get_data()
    cycle_map = {
        "paper": list(settings.PAPER_STYLES.keys()),
        "ink": list(settings.INK_COLORS.keys()),
        "size": list(settings.FONT_SIZES.keys()),
        "fmt": list(settings.OUTPUT_FORMATS.keys()),
    }
    opts = cycle_map.get(field)
    if not opts:
        await cb.answer()
        return
    cur = data.get(field, opts[0])
    nxt = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
    await state.update_data(**{field: nxt})
    data = await state.get_data()
    font_label, _ = await _get_font_info(data.get("font_id"))
    await cb.message.edit_reply_markup(
        reply_markup=doc_setup_keyboard(
            font_label, data.get("paper", "lined"), data.get("ink", "blue"), data.get("size", "medium"), data.get("fmt", "image")
        )
    )
    await cb.answer()


@router.callback_query(F.data == "doc_cancel")
async def cb_doc_cancel(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await cb.message.edit_text("❌ Бекор карда шуд.")
    await cb.answer()


@router.callback_query(F.data == "doc_render")
async def cb_doc_render(cb: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not await _ensure_sub(bot, cb):
        return
    data = await state.get_data()
    text = (data.get("doc_text") or "").strip()
    if not text:
        await cb.answer("Аввал матн ё файл фиристед!", show_alert=True)
        return

    font_id = data.get("font_id")
    paper = data.get("paper", "lined")
    ink = data.get("ink", "blue")
    size = data.get("size", "medium")
    fmt = data.get("fmt", "image")

    await cb.message.edit_text("⏳ <b>Дар ҳоли омода кардани дастнавис...</b>")
    await cb.answer()

    _label, font_path = await _get_font_info(font_id)
    await _save_user_settings(cb.from_user.id, font_id, paper, ink, size, fmt, inc_doc=True)

    res = await sync_to_async(render_handwritten_pages)(
        text=text,
        out_dir=settings.TEMP_DIR,
        prefix=f"bot_{cb.from_user.id}_{secrets.token_hex(4)}",
        font_path=font_path,
        paper_style=paper,
        ink_color=ink,
        font_size=size,
        output_format=fmt,
    )
    files = res["files"]
    truncated = res["truncated"]

    try:
        if fmt == "pdf":
            await cb.message.answer_document(
                FSInputFile(files[0]),
                caption="✅ <b>Дастнависи шумо омода шуд!</b>" + ("\n⚠️ Танҳо аввалин 20 саҳифа сохта шуд." if truncated else ""),
            )
        else:
            for idx, fp in enumerate(files, start=1):
                cap = "✅ <b>Дастнависи шумо омода шуд!</b>" if idx == len(files) else ""
                if idx == len(files) and truncated:
                    cap += "\n⚠️ Танҳо аввалин 20 саҳифа сохта шуд."
                await cb.message.answer_photo(FSInputFile(fp), caption=cap or None)
    finally:
        for fp in files:
            Path(fp).unlink(missing_ok=True)
    await state.clear()