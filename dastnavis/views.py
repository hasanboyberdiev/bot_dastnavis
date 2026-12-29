import base64
import json
import secrets
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.http import FileResponse, Http404, HttpRequest, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import BotUser, HandwritingFont, MandatoryChannel
from .services.extractor import extract_text_from_file
from .services.renderer import render_handwritten_pages, safe_font_stem
from .services.telegram_auth import (
    get_unsubscribed_channels_sync,
    resolve_webapp_user,
    send_file_to_telegram,
)


def _auth_user(request: HttpRequest) -> tuple[BotUser | None, bool, JsonResponse | None]:
    init_data = request.headers.get("X-Telegram-Init-Data") or request.GET.get("initData", "")
    tg_user = resolve_webapp_user(init_data)
    if not tg_user or not tg_user.get("id"):
        return None, False, JsonResponse(
            {"error": "Лутфан Web App-ро аз дохили Telegram кушоед."},
            status=401,
            json_dumps_params={"ensure_ascii": False},
        )
    uid = int(tg_user["id"])
    full_name = f"{tg_user.get('first_name', '')} {tg_user.get('last_name', '')}".strip() or "User"
    username = tg_user.get("username")
    user, _ = BotUser.objects.update_or_create(
        user_id=uid,
        defaults={"full_name": full_name[:180], "username": username},
    )
    is_admin = uid in settings.ADMIN_IDS
    return user, is_admin, None


def _require_admin(is_admin: bool) -> JsonResponse | None:
    if not is_admin:
        return JsonResponse(
            {"error": "Дастрасӣ танҳо барои админ."},
            status=403,
            json_dumps_params={"ensure_ascii": False},
        )
    return None


def index(request: HttpRequest):
    return render(request, "dastnavis/index.html")


@require_GET
def api_bootstrap(request: HttpRequest):
    user, is_admin, err = _auth_user(request)
    if err:
        return err

    missing = get_unsubscribed_channels_sync(user.user_id)
    fonts = list(HandwritingFont.objects.all())

    return JsonResponse(
        {
            "user": {
                "id": user.user_id,
                "full_name": user.full_name,
                "is_admin": is_admin,
            },
            "subscribed": len(missing) == 0,
            "missing_channels": missing,
            "fonts": [{"id": f.id, "name": f.name} for f in fonts],
            "options": {
                "paper_styles": [{"key": k, "label": v} for k, v in settings.PAPER_STYLES.items()],
                "ink_colors": [{"key": k, "label": v["label"]} for k, v in settings.INK_COLORS.items()],
                "font_sizes": [{"key": k, "label": f"{v['label']} ({v['px']}pt)"} for k, v in settings.FONT_SIZES.items()],
                "output_formats": [{"key": k, "label": v} for k, v in settings.OUTPUT_FORMATS.items()],
            },
            "defaults": {
                "font_id": user.font_id,
                "paper_style": user.paper_style or "lined",
                "ink_color": user.ink_color or "blue",
                "font_size": user.font_size or "medium",
                "output_format": user.output_format or "image",
            },
        },
        json_dumps_params={"ensure_ascii": False},
    )


@csrf_exempt
@require_POST
def api_generate(request: HttpRequest):
    user, _is_admin, err = _auth_user(request)
    if err:
        return err

    missing = get_unsubscribed_channels_sync(user.user_id)
    if missing:
        return JsonResponse(
            {
                "error": "Аввал ба ҳамаи каналҳои ҳатмӣ обуна шавед.",
                "subscribed": False,
                "missing_channels": missing,
            },
            status=403,
            json_dumps_params={"ensure_ascii": False},
        )

    text = (request.POST.get("text") or "").strip()
    uploaded = request.FILES.get("file")
    if uploaded:
        ext = Path(uploaded.name).suffix.lower()
        if ext not in (".pdf", ".docx", ".txt"):
            return JsonResponse(
                {"error": "Танҳо .pdf, .docx ё .txt қабул карда мешавад."},
                status=400,
                json_dumps_params={"ensure_ascii": False},
            )
        tmp_in = settings.TEMP_DIR / f"webin_{user.user_id}_{secrets.token_hex(4)}{ext}"
        with open(tmp_in, "wb") as out:
            for chunk in uploaded.chunks():
                out.write(chunk)
        try:
            extracted = extract_text_from_file(tmp_in)
            if extracted:
                text = extracted
        finally:
            tmp_in.unlink(missing_ok=True)

    if not text:
        return JsonResponse(
            {"error": "Лутфан матн нависед ё файл интихоб кунед."},
            status=400,
            json_dumps_params={"ensure_ascii": False},
        )

    font_id_raw = (request.POST.get("font_id") or "").strip()
    font_obj = None
    font_path = None
    if font_id_raw.isdigit():
        font_obj = HandwritingFont.objects.filter(id=int(font_id_raw)).first()
        if font_obj and font_obj.file_path:
            font_path = font_obj.file_path
        else:
            font_obj = None

    paper = request.POST.get("paper_style", "lined")
    if paper not in settings.PAPER_STYLES:
        paper = "lined"
    ink = request.POST.get("ink_color", "blue")
    if ink not in settings.INK_COLORS:
        ink = "blue"
    size = request.POST.get("font_size", "medium")
    if size not in settings.FONT_SIZES:
        size = "medium"
    fmt = request.POST.get("output_format", "image")
    if fmt not in settings.OUTPUT_FORMATS:
        fmt = "image"
    send_to_tg = (request.POST.get("send_to_tg") or "").lower() in ("true", "1", "yes")

    user.font = font_obj
    user.paper_style = paper
    user.ink_color = ink
    user.font_size = size
    user.output_format = fmt
    user.docs_count += 1
    user.save()

    try:
        res = render_handwritten_pages(
            text=text,
            out_dir=settings.TEMP_DIR,
            prefix=f"web_{user.user_id}_{secrets.token_hex(4)}",
            font_path=font_path,
            paper_style=paper,
            ink_color=ink,
            font_size=size,
            output_format=fmt,
        )
        files = res["files"]
        truncated = res["truncated"]

        sent = False
        if send_to_tg:
            if fmt == "pdf":
                sent = send_file_to_telegram(
                    user.user_id,
                    files[0],
                    is_pdf=True,
                    caption="✅ Дастнависи шумо аз Web App омода шуд!",
                )
            else:
                sent = all(send_file_to_telegram(user.user_id, fp, is_pdf=False) for fp in files)

        if fmt == "pdf":
            pdf_name = Path(files[0]).name
            return JsonResponse(
                {
                    "ok": True,
                    "format": "pdf",
                    "pages": 1,
                    "truncated": truncated,
                    "download_url": f"/api/download/{pdf_name}/",
                    "sent_to_tg": sent,
                },
                json_dumps_params={"ensure_ascii": False},
            )

        images = []
        for fp in files:
            p = Path(fp)
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            images.append({"name": p.name, "url": f"data:image/jpeg;base64,{b64}"})
            p.unlink(missing_ok=True)

        return JsonResponse(
            {
                "ok": True,
                "format": "image",
                "pages": len(images),
                "truncated": truncated,
                "images": images,
                "sent_to_tg": sent,
            },
            json_dumps_params={"ensure_ascii": False},
        )
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500, json_dumps_params={"ensure_ascii": False})


@require_GET
def api_download(request: HttpRequest, filename: str):
    safe = Path(filename).name
    path = settings.TEMP_DIR / safe
    if not path.is_file():
        raise Http404("File not found")
    return FileResponse(open(path, "rb"), as_attachment=True, filename=safe, content_type="application/pdf")


@require_GET
def api_admin_stats(request: HttpRequest):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    total_docs = BotUser.objects.aggregate(s=Sum("docs_count"))["s"] or 0
    return JsonResponse(
        {
            "total_users": BotUser.objects.count(),
            "total_docs": total_docs,
            "total_fonts": HandwritingFont.objects.count(),
            "total_channels": MandatoryChannel.objects.count(),
        }
    )


@csrf_exempt
@require_POST
def api_admin_add_font(request: HttpRequest):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"error": "Файли ҳуруф интихоб нашудааст."}, status=400, json_dumps_params={"ensure_ascii": False})
    ext = Path(uploaded.name).suffix.lower()
    if ext not in (".ttf", ".otf"):
        return JsonResponse({"error": "Танҳо .ttf ё .otf қабул карда мешавад."}, status=400, json_dumps_params={"ensure_ascii": False})

    safe_name = f"{secrets.token_hex(4)}_{safe_font_stem(Path(uploaded.name).stem)}{ext}"
    dest = settings.FONTS_DIR / safe_name
    with open(dest, "wb") as out:
        for chunk in uploaded.chunks():
            out.write(chunk)

    name = (request.POST.get("name") or uploaded.name).strip()[:50]
    font = HandwritingFont.objects.create(name=name, filename=safe_name)
    return JsonResponse({"ok": True, "font": {"id": font.id, "name": font.name}}, json_dumps_params={"ensure_ascii": False})


@csrf_exempt
@require_POST
def api_admin_del_font(request: HttpRequest, font_id: int):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    font = HandwritingFont.objects.filter(id=font_id).first()
    if font:
        fp = font.file_path
        if fp:
            fp.unlink(missing_ok=True)
        font.delete()
    return JsonResponse({"ok": True})


@require_GET
def api_admin_channels(request: HttpRequest):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    channels = [
        {"id": c.id, "chat_id": c.chat_id, "title": c.title, "invite_link": c.invite_link}
        for c in MandatoryChannel.objects.all()
    ]
    return JsonResponse({"channels": channels}, json_dumps_params={"ensure_ascii": False})


@csrf_exempt
@require_POST
def api_admin_add_channel(request: HttpRequest):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    try:
        body = json.loads(request.body.decode("utf-8")) if request.body else request.POST
    except json.JSONDecodeError:
        body = request.POST

    chat_id = (body.get("chat_id") or "").strip()
    invite_link = (body.get("invite_link") or "").strip()
    title = (body.get("title") or chat_id).strip()[:50]

    if not (chat_id.startswith("@") or chat_id.lstrip("-").isdigit()):
        return JsonResponse(
            {"error": "Формати нодуруст. @username ё -100... ворид кунед."},
            status=400,
            json_dumps_params={"ensure_ascii": False},
        )
    if not (invite_link.startswith("https://t.me/") or invite_link.startswith("http://t.me/")):
        return JsonResponse(
            {"error": "Пайванд бояд бо https://t.me/ оғоз шавад."},
            status=400,
            json_dumps_params={"ensure_ascii": False},
        )

    MandatoryChannel.objects.update_or_create(
        chat_id=chat_id,
        defaults={"title": title, "invite_link": invite_link},
    )
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def api_admin_del_channel(request: HttpRequest, channel_id: int):
    _user, is_admin, err = _auth_user(request)
    if err:
        return err
    adm_err = _require_admin(is_admin)
    if adm_err:
        return adm_err

    MandatoryChannel.objects.filter(id=channel_id).delete()
    return JsonResponse({"ok": True})
