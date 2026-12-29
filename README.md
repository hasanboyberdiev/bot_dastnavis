# Bot Dastnavis — Python (aiogram 3) + Django

Tojik tilidagi qo‘lyozma (daftarga yozilgan ko‘rinish) Telegram boti va qishki animatsiyali Web App (Mini App). Ikkalasi bitta **Django ORM (SQLite)** bazasidan foydalanadi — shriftlar, foydalanuvchilar va majburiy obuna kanallari 1-ga-1 sinxron ishlaydi.

## 1. `.env` faylini sozlash

Loyiha ichidagi `.env` faylini ochib, o‘zingizning ma’lumotlaringizni kiriting:

```env
BOT_TOKEN=123456:ABC...
ADMIN_IDS=123456789
WEBAPP_URL=https://sizning-tunnel.trycloudflare.com
DJANGO_SECRET_KEY=istalgan_uzun_tasodifiy_matn
DJANGO_DEBUG=True
ALLOW_DEV_LOCAL=False
```

> **Muhim:** `.gitignore` fayli `.env`, `*.db` va `bot_dastnavis_data/` ni GitHubga yuklashdan himoya qiladi. Hech qachon `.env` faylini GitHubga majburan (`git add -f`) qo‘shmang!

## 2. O‘rnatish (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
```

## 3. Ishga tushirish (3 ta oyna)

**1-oyna — Django Web App serveri:**
```powershell
.venv\Scripts\activate
python manage.py runserver 127.0.0.1:8000
```

**2-oyna — Cloudflare HTTPS tunnel (Telegram Web App uchun):**
```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```
Chiqgan `https://....trycloudflare.com` manzilini `.env` dagi `WEBAPP_URL` ga yozing.

**3-oyna — Telegram bot:**
```powershell
.venv\Scripts\activate
python run_bot.py
```

## 4. Brauzerda Telegramsiz test qilish (ixtiyoriy)

`.env` da vaqtincha `ALLOW_DEV_LOCAL=True` qilib, Django serverni qayta ishga tushiring va `http://127.0.0.1:8000/` ni oching. Serverga (production) qo‘yishda albatta `ALLOW_DEV_LOCAL=False` va `DJANGO_DEBUG=False` qiling.

## 5. GitHubga yuklash

```powershell
git init
git add .
git status   # .env ko'rinmasligi kerak!
git commit -m "Initial commit: Bot Dastnavis (aiogram 3 + Django)"
git branch -M main
git remote add origin https://github.com/USERNAME/REPO_NOMI.git
git push -u origin main
```

## 6. Django Admin panel (qo‘shimcha)

Istasangiz:
```powershell
python manage.py createsuperuser
```
Va `http://127.0.0.1:8000/django-admin/` manzilidan barcha jadvallarni boshqarishingiz mumkin.
