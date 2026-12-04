"""Точка входа: запуск бота в режиме long polling с корректным завершением."""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.handlers import location

logger = logging.getLogger("geo_bot")


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    # httpx на уровне INFO пишет полные URL запросов — в них может оказаться токен.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(location.router)
    return dp


async def run(settings: Settings) -> None:
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = build_dispatcher()
    try:
        me = await bot.get_me()
        logger.info("Бот запущен: @%s (id=%s)", me.username, me.id)
        # Сбрасываем накопленные апдейты, чтобы не отвечать на старые сообщения.
        await bot.delete_webhook(drop_pending_updates=True)
        # start_polling сам обрабатывает SIGINT/SIGTERM и завершается корректно.
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Бот остановлен")


def main() -> None:
    try:
        settings = get_settings()
    except ValidationError as exc:
        print(f"Ошибка конфигурации:\n{exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    setup_logging(settings.log_level)
    try:
        asyncio.run(run(settings))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
