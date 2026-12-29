import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-change-me")
DEBUG = _env_bool("DJANGO_DEBUG", True)

_hosts_raw = os.getenv("DJANGO_ALLOWED_HOSTS", "*")
ALLOWED_HOSTS = [h.strip() for h in _hosts_raw.split(",") if h.strip()] or ["*"]

# CSRF trusted origins for Cloudflare Tunnel / HTTPS Mini App
CSRF_TRUSTED_ORIGINS = [
    "https://*.trycloudflare.com",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]

# Telegram & Bot settings (from .env)
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = [
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
]
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")
ALLOW_DEV_LOCAL = _env_bool("ALLOW_DEV_LOCAL", False)

# External persistent data folder (outside code dir so updates never erase data)
_data_dir_raw = os.getenv("DATA_DIR", "../bot_dastnavis_data")
DATA_DIR = (BASE_DIR / _data_dir_raw).resolve()
FONTS_DIR = DATA_DIR / "fonts"
TEMP_DIR = DATA_DIR / "temp"
DB_PATH = DATA_DIR / "database.db"

for _d in (DATA_DIR, FONTS_DIR, TEMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

MAX_PAGES = int(os.getenv("MAX_PAGES", "20"))
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024

# Tajik UI Options (shared by Bot & Web App)
PAPER_STYLES = {
    "plain": "📄 Варақи сафед",
    "grid": "🔲 Дафтари катакчадор",
    "lined": "📃 Дафтари хаткашида",
}

INK_COLORS = {
    "blue": {"label": "🔵 Кабуд", "rgb": (24, 52, 148)},
    "black": {"label": "⚫ Сиёҳ", "rgb": (28, 30, 36)},
    "red": {"label": "🔴 Сурх", "rgb": (182, 34, 38)},
}

FONT_SIZES = {
    "small": {"label": "Хурд", "px": 26},
    "medium": {"label": "Миёна", "px": 33},
    "large": {"label": "Калон", "px": 40},
}

OUTPUT_FORMATS = {
    "image": "🖼 Расм (JPG)",
    "pdf": "📕 Ҳуҷҷати PDF",
}

# Fallback Cyrillic fonts if admin hasn't uploaded any font yet
FALLBACK_FONTS = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]

# Optional Telegram Premium / Fragment animated emoji IDs (Bot API 9.4+)
EMOJI_IDS = {
    "write": "",
    "help": "",
    "admin": "",
    "ok": "",
    "cancel": "",
    "delete": "",
    "font": "",
    "paper": "",
    "ink": "",
    "pdf": "",
    "stats": "",
    "channel": "",
    "broadcast": "",
    "webapp": "",
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "dastnavis",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    # Note: XFrameOptionsMiddleware omitted so Telegram Web App iframe embeds cleanly
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(DB_PATH),
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dushanbe"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
