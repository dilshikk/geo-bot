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
from app.handlers import group, location
from app.parsers.geocode import NominatimGeocoder
from app.rate_limit import RateLimiter
from app.safe_http import SafeFetcher, build_client
from app.security import AccessMiddleware

logger = logging.getLogger("geo_bot")


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    # httpx на уровне INFO пишет полные URL запросов — в них может оказаться токен или адрес.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def build_dispatcher(
    settings: Settings, fetcher: SafeFetcher, geocoder: NominatimGeocoder
) -> Dispatcher:
    user_limiter = RateLimiter(limit=settings.rate_limit_per_minute, window=60.0)
    chat_limiter = RateLimiter(limit=settings.group_rate_limit_per_minute, window=60.0)
    # Значения попадают в хендлеры как одноимённые аргументы.
    dp = Dispatcher(
        fetcher=fetcher,
        geocoder=geocoder,
        user_limiter=user_limiter,
        chat_limiter=chat_limiter,
    )
    access = AccessMiddleware(allowed_user_ids=settings.allowed_user_ids, limiter=user_limiter)
    dp.message.outer_middleware(access)
    dp.include_router(group.router)
    dp.include_router(location.router)
    return dp


async def run(settings: Settings) -> None:
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    http_client = build_client(settings.http_timeout_seconds)
    fetcher = SafeFetcher(
        http_client,
        max_bytes=settings.http_max_bytes,
        total_timeout=settings.http_timeout_seconds,
    )
    geocoder = NominatimGeocoder(
        http_client,
        url=settings.nominatim_url,
        user_agent=settings.nominatim_user_agent,
        language=settings.nominatim_language,
        timeout=settings.http_timeout_seconds,
    )
    dp = build_dispatcher(settings, fetcher, geocoder)
    try:
        me = await bot.get_me()
        # Нужен групповому хендлеру, чтобы узнавать упоминания «@bot» и ответы боту.
        dp["bot_user"] = me
        logger.info("Бот запущен: @%s (id=%s)", me.username, me.id)
        if settings.allowed_user_ids:
            logger.info("Allowlist включён: %d пользователей", len(settings.allowed_user_ids))
        if "change-me" in settings.nominatim_user_agent:
            logger.warning(
                "Укажите свой контакт в NOMINATIM_USER_AGENT — этого требует Nominatim"
            )
        # Сбрасываем накопленные апдейты, чтобы не отвечать на старые сообщения.
        await bot.delete_webhook(drop_pending_updates=True)
        # start_polling сам обрабатывает SIGINT/SIGTERM и завершается корректно.
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await http_client.aclose()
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
