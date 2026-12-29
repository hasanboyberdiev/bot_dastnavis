from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from django.conf import settings


def _emoji(key: str | None) -> str | None:
    if not key:
        return None
    val = settings.EMOJI_IDS.get(key, "")
    return val or None


def make_inline_btn(
    text: str,
    callback_data: str | None = None,
    url: str | None = None,
    style: str | None = None,
    emoji_key: str | None = None,
) -> InlineKeyboardButton:
    kwargs: dict = {"text": text}
    if callback_data is not None:
        kwargs["callback_data"] = callback_data
    elif url is not None:
        kwargs["url"] = url
    if style in ("primary", "success", "danger"):
        kwargs["style"] = style
    eid = _emoji(emoji_key)
    if eid:
        kwargs["icon_custom_emoji_id"] = eid
    return InlineKeyboardButton(**kwargs)


def make_reply_btn(
    text: str,
    style: str | None = None,
    emoji_key: str | None = None,
    web_app_url: str | None = None,
) -> KeyboardButton:
    kwargs: dict = {"text": text}
    if web_app_url and web_app_url.startswith("https://"):
        kwargs["web_app"] = WebAppInfo(url=web_app_url)
    if style in ("primary", "success", "danger"):
        kwargs["style"] = style
    eid = _emoji(emoji_key)
    if eid:
        kwargs["icon_custom_emoji_id"] = eid
    return KeyboardButton(**kwargs)


def main_reply_keyboard(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = [
        [
            make_reply_btn("✍️ Сохтани дастнавис", style="success", emoji_key="write"),
            make_reply_btn("ℹ️ Кӯмак", style="primary", emoji_key="help"),
        ]
    ]
    if is_admin:
        rows.append([make_reply_btn("🛠 Панели админ", style="danger", emoji_key="admin")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def sub_gate_keyboard(channels: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [make_inline_btn(f"📢 {ch['title']}", url=ch["invite_link"], style="primary", emoji_key="channel")]
        for ch in channels
    ]
    rows.append([make_inline_btn("✅ Тасдиқ кардан", callback_data="check_sub", style="success", emoji_key="ok")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def doc_setup_keyboard(
    font_label: str,
    paper: str,
    ink: str,
    size: str,
    fmt: str,
) -> InlineKeyboardMarkup:
    paper_lbl = settings.PAPER_STYLES.get(paper, paper)
    ink_lbl = settings.INK_COLORS.get(ink, {}).get("label", ink)
    size_lbl = settings.FONT_SIZES.get(size, {}).get("label", size)
    fmt_lbl = settings.OUTPUT_FORMATS.get(fmt, fmt)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_inline_btn(f"🔤 Ҳуруф: {font_label}", callback_data="doc_pick:font", style="primary", emoji_key="font")],
            [
                make_inline_btn(paper_lbl, callback_data="doc_cycle:paper", emoji_key="paper"),
                make_inline_btn(ink_lbl, callback_data="doc_cycle:ink", emoji_key="ink"),
            ],
            [
                make_inline_btn(f"🔠 {size_lbl}", callback_data="doc_cycle:size"),
                make_inline_btn(fmt_lbl, callback_data="doc_cycle:fmt", emoji_key="pdf"),
            ],
            [make_inline_btn("✨ Сохтани дастнавис", callback_data="doc_render", style="success", emoji_key="ok")],
            [make_inline_btn("❌ Бекор кардан", callback_data="doc_cancel", style="danger", emoji_key="cancel")],
        ]
    )


def fonts_picker_keyboard(fonts: list[dict], current_font_id: int | None) -> InlineKeyboardMarkup:
    rows = [
        [
            make_inline_btn(
                ("✅ " if not current_font_id else "") + "Стандартӣ (пешфарз)",
                callback_data="doc_set_font:0",
                style="primary" if not current_font_id else None,
            )
        ]
    ]
    for f in fonts:
        mark = "✅ " if current_font_id == f["id"] else ""
        rows.append([make_inline_btn(f"{mark}✍️ {f['name']}", callback_data=f"doc_set_font:{f['id']}")])
    rows.append([make_inline_btn("⬅️ Бозгашт", callback_data="doc_back", style="danger")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_inline_btn("📊 Омор", callback_data="adm_stats", style="primary", emoji_key="stats")],
            [
                make_inline_btn("➕ Ҳуруф", callback_data="adm_add_font", style="success", emoji_key="font"),
                make_inline_btn("🗑 Ҳуруфҳо", callback_data="adm_list_fonts", style="danger", emoji_key="delete"),
            ],
            [
                make_inline_btn("➕ Канал", callback_data="adm_add_ch", style="success", emoji_key="channel"),
                make_inline_btn("🗑 Каналҳо", callback_data="adm_list_ch", style="danger", emoji_key="delete"),
            ],
            [make_inline_btn("📣 Паём ба ҳама (Рассилка)", callback_data="adm_broadcast", style="primary", emoji_key="broadcast")],
        ]
    )


def webapp_inline_keyboard() -> InlineKeyboardMarkup | None:
    url = settings.WEBAPP_URL
    if not url.startswith("https://"):
        return None
    btn = InlineKeyboardButton(text="🚀 Кушодани Дастнавис", web_app=WebAppInfo(url=url))
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])
