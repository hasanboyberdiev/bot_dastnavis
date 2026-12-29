"""
Bot Dastnavis — Telegram bot (aiogram 3) Django ORM bilan birga ishlaydi.
Ishga tushirish: python run_bot.py
"""
import asyncio
import logging
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from django.conf import settings

from bot.handlers import router


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    token = settings.BOT_TOKEN.strip()
    if not token or token == "BU_YERGA_BOT_TOKEN_QO_YING":
        print(
            "XATOLIK: .env faylida BOT_TOKEN kiritilmagan! "
            "@BotFather dan olingan haqiqiy tokenni yozing.",
            file=sys.stderr,
        )
        sys.exit(1)

    bot = Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("🤖 Bot Dastnavis ishga tushdi! (Django ORM + aiogram 3)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
