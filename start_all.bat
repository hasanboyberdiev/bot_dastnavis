@echo off
title Bot Dastnavis Launcher
cd /d "%~dp0"
start "1 - Django Web App" cmd /k "python manage.py runserver 127.0.0.1:8000"
start "2 - Cloudflare HTTPS" cmd /k "cloudflared tunnel --url http://127.0.0.1:8000"
timeout /t 2 >nul
start "3 - Telegram Bot" cmd /k "python run_bot.py"
