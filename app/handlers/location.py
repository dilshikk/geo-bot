"""Личные сообщения: распознаёт ввод и отправляет sendLocation.

Команды ``/start`` и ``/help`` работают везде, остальные обработчики — только
в личном чате. Группы обрабатывает ``app.handlers.group``.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.config import get_settings
from app.extractor import ExtractError, extract_point
from app.handlers.replies import error_text, send_point
from app.parsers.geocode import Geocoder
from app.parsers.telegram import point_from_location
from app.safe_http import SafeFetcher
from app.utils.formatters import (
    HELP_TEXT,
    INVALID_LOCATION_TEXT,
    NOT_FOUND_TEXT,
    NOT_SUPPORTED_TEXT,
    START_TEXT,
    format_point_summary,
    too_long_text,
)
from app.utils.keyboards import point_keyboard

logger = logging.getLogger(__name__)

router = Router(name="location")

_PRIVATE = F.chat.type == ChatType.PRIVATE


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(START_TEXT, disable_web_page_preview=True)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, disable_web_page_preview=True)


@router.message(_PRIVATE, F.text)
async def handle_text(message: Message, fetcher: SafeFetcher, geocoder: Geocoder) -> None:
    text = message.text or ""
    limit = get_settings().max_input_length
    if len(text) > limit:
        await message.answer(too_long_text(limit))
        return

    try:
        point = await extract_point(text, fetcher, geocoder)
    except ExtractError as exc:
        await message.answer(error_text(exc), disable_web_page_preview=True)
        return

    if point is None:
        await message.answer(NOT_FOUND_TEXT, disable_web_page_preview=True)
        return

    # Координаты не логируем: это персональные данные пользователя.
    logger.info("Точка распознана для user_id=%s", message.from_user and message.from_user.id)
    await send_point(message, point)


@router.message(_PRIVATE, F.location)
async def handle_location(message: Message) -> None:
    """Геопозиция или место (venue) из Telegram.

    Точка у пользователя уже есть, поэтому sendLocation не повторяем —
    отвечаем координатами для копирования и кнопками карт.
    """
    location = message.location
    if location is None:
        return
    title = message.venue.title if message.venue else None
    point = point_from_location(location.latitude, location.longitude, title)
    if point is None:
        await message.answer(INVALID_LOCATION_TEXT)
        return
    logger.info("Геопозиция получена от user_id=%s", message.from_user and message.from_user.id)
    await message.answer(format_point_summary(point), reply_markup=point_keyboard(point))


@router.message(_PRIVATE)
async def handle_other(message: Message) -> None:
    # Фото, стикеры, голосовые и т.п. — бот принимает только текст и геопозицию.
    await message.answer(NOT_SUPPORTED_TEXT, disable_web_page_preview=True)
