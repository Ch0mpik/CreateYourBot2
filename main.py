# BotFactory — AI-powered Telegram bot builder
# Language: Python 3.11+ | File: main.py | Target: Linux / Railway / VPS
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import BOT_TOKEN
from database import init_db
from middleware import RegistrationMiddleware
from handlers import start, create, payment, admin, tiktok, crypto_payment

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s — %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN)
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.middleware(RegistrationMiddleware())
    dp.callback_query.middleware(RegistrationMiddleware())

    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(create.router)
    dp.include_router(payment.router)
    dp.include_router(crypto_payment.router)
    dp.include_router(tiktok.router)

    await init_db()
    logger.info("BotFactory is online.")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
