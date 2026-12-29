#!/bin/bash
cd /var/www/dcn730/data/bot_dastnavis_django || exit 1

# Bot ishlamayotgan bo'lsa qayta yoqish
if ! pgrep -f "bot_dastnavis_django/run_bot.py" > /dev/null; then
    nohup /var/www/dcn730/data/bot_dastnavis_django/.venv/bin/python \
      /var/www/dcn730/data/bot_dastnavis_django/run_bot.py >> /var/www/dcn730/data/bot_dastnavis.log 2>&1 &
fi

# Django (Gunicorn) ishlamayotgan bo'lsa qayta yoqish
if ! pgrep -f "gunicorn config.wsgi:application" > /dev/null; then
    nohup /var/www/dcn730/data/bot_dastnavis_django/.venv/bin/gunicorn config.wsgi:application \
      --bind 127.0.0.1:8000 --workers 2 --timeout 120 >> /var/www/dcn730/data/django_web.log 2>&1 &
fi
