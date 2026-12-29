import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from django.conf import settings
import requests

from dastnavis.models import MandatoryChannel


def tg_api_request(method: str, data: dict | None = None, files: dict | None = None) -> dict:
    if not settings.BOT_TOKEN:
        return {"ok": False, "description": "BOT_TOKEN empty"}
    url = f"https://api.telegram.org/bot{settings.BOT_TOKEN}/{method}"
    try:
        resp = requests.post(url, data=data or {}, files=files, timeout=30)
        return resp.json()
    except Exception as exc:
        return {"ok": False, "description": str(exc)}


def validate_init_data(init_data: str) -> dict | None:
    if not init_data or not settings.BOT_TOKEN:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", settings.BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    calc_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calc_hash, received_hash):
        return None

    user_raw = pairs.get("user")
    if not user_raw:
        return None
    try:
        u = json.loads(user_raw)
        return u if isinstance(u, dict) else None
    except json.JSONDecodeError:
        return None


def resolve_webapp_user(init_data: str) -> dict | None:
    user = validate_init_data(init_data)
    if user:
        return user
    if settings.ALLOW_DEV_LOCAL and settings.ADMIN_IDS:
        return {
            "id": settings.ADMIN_IDS[0],
            "first_name": "Local Admin",
            "username": "local_dev",
        }
    return None


def get_unsubscribed_channels_sync(user_id: int) -> list[dict]:
    if user_id in settings.ADMIN_IDS:
        return []
    channels = list(MandatoryChannel.objects.all())
    if not channels:
        return []
    missing: list[dict] = []
    for ch in channels:
        res = tg_api_request("getChatMember", {"chat_id": ch.chat_id, "user_id": user_id})
        if not res.get("ok"):
            continue
        status = res.get("result", {}).get("status", "left")
        if status in ("left", "kicked"):
            missing.append({
                "id": ch.id,
                "chat_id": ch.chat_id,
                "title": ch.title,
                "invite_link": ch.invite_link,
            })
    return missing


def send_file_to_telegram(chat_id: int, file_path: str, is_pdf: bool, caption: str = "") -> bool:
    method = "sendDocument" if is_pdf else "sendPhoto"
    field = "document" if is_pdf else "photo"
    data = {"chat_id": str(chat_id)}
    if caption:
        data["caption"] = caption
        data["parse_mode"] = "HTML"
    with open(file_path, "rb") as fh:
        res = tg_api_request(method, data=data, files={field: fh})
    return bool(res.get("ok"))
