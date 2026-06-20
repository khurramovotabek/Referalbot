"""Telegram Referral Bot — main entry point."""

import asyncio
import logging
import sys

from typing import Any, Awaitable, Callable

from aiogram import Bot, BaseMiddleware, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import TelegramObject

from config import BOT_TOKEN
from database import Database
from handlers import get_all_routers


class DatabaseMiddleware(BaseMiddleware):
    """Inject database instance into handler context."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["db"] = self.db
        return await handler(event, data)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot, db: Database) -> None:
    """Run startup tasks."""
    await db.connect()
    bot_info = await bot.get_me()
    logger.info("Bot started: @%s (ID: %s)", bot_info.username, bot_info.id)


async def on_shutdown(db: Database) -> None:
    """Run shutdown tasks."""
    await db.close()
    logger.info("Bot stopped")


async def main() -> None:
    """Initialize and run the bot."""
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    db = Database()

    # Inject database into all handlers via middleware
    dp.update.middleware(DatabaseMiddleware(db))

    # Register all routers
    for router in get_all_routers():
        dp.include_router(router)

    try:
        await on_startup(bot, db)
        await dp.start_polling(bot)
    finally:
        await on_shutdown(db)
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
