"""Сообщения в группах и супергруппах.

Команды (``/start@bot``, ``/help@bot``) обрабатывает ``app.handlers.location``.
Всё остальное, кроме текста (стикеры, фото, геопозиции), в группе игнорируется.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import Message, User

from app.config import get_settings
from app.extractor import ExtractError, extract_point
from app.groups import GROUP_CHAT_TYPES, parse_group_message
from app.handlers.replies import error_text, send_point
from app.parsers.geocode import Geocoder
from app.rate_limit import Decision, RateLimiter
from app.safe_http import SafeFetcher
from app.utils.formatters import HELP_TEXT, NOT_FOUND_TEXT

logger = logging.getLogger(__name__)

router = Router(name="group")
router.message.filter(F.chat.type.in_(GROUP_CHAT_TYPES))


@router.message(F.text, ~F.text.startswith("/"))
async def handle_group_text(
    message: Message,
    bot_user: User,
    fetcher: SafeFetcher,
    geocoder: Geocoder,
    user_limiter: RateLimiter,
    chat_limiter: RateLimiter,
) -> None:
    text = message.text or ""
    user = message.from_user
    if user is None or len(text) > get_settings().max_input_length:
        return

    replied = message.reply_to_message
    request = parse_group_message(
        text,
        bot_username=bot_user.username,
        bot_id=bot_user.id,
        reply_to_user_id=replied.from_user.id if replied and replied.from_user else None,
    )
    if request is None:
        return

    # Лимит считаем только здесь, для сообщений, на которые бот реагирует.
    # Превышение — молча: бот не должен сам флудить в группе.
    if user_limiter.check(user.id) is not Decision.ALLOWED:
        return
    if chat_limiter.check(message.chat.id) is not Decision.ALLOWED:
        return

    if not request.text:  # только «@bot» без текста
        await message.reply(HELP_TEXT, disable_web_page_preview=True)
        return

    # Адрес ищем только по прямому обращению: иначе любая фраза в чате шла бы в геокодер.
    try:
        point = await extract_point(
            request.text, fetcher, geocoder if request.addressed else None
        )
    except ExtractError as exc:
        if request.addressed:
            await message.reply(error_text(exc), disable_web_page_preview=True)
        return

    if point is None:
        if request.addressed:
            await message.reply(NOT_FOUND_TEXT, disable_web_page_preview=True)
        return

    logger.info("Точка распознана в группе chat_id=%s", message.chat.id)
    await send_point(message, point, as_reply=True)
