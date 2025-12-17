import asyncio
import logging
import os

from aiogram import Dispatcher, Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from db import Base, engine
from dotenv import load_dotenv
from handlers import (
    start_handler,
    utils_handler,
    catalog_handler,
    admin_handler,
    order_handler,
)

load_dotenv()

bot_key = os.getenv("BOT_URL")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    bot = Bot(token=bot_key, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    Base.metadata.create_all(bind=engine)

    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(start_handler.router)
    dp.include_router(utils_handler.router)
    dp.include_router(catalog_handler.router)
    dp.include_router(order_handler.router)
    dp.include_router(admin_handler.router)

    logger.info("Bot started")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
