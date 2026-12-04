"""Единый обработчик сообщений: распознаёт ввод и отправляет sendLocation."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.config import get_settings
from app.extractor import extract_point
from app.utils.formatters import (
    HELP_TEXT,
    NOT_FOUND_TEXT,
    NOT_SUPPORTED_TEXT,
    START_TEXT,
    format_point_summary,
    too_long_text,
)

logger = logging.getLogger(__name__)

router = Router(name="location")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(START_TEXT, disable_web_page_preview=True)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, disable_web_page_preview=True)


@router.message(F.text)
async def handle_text(message: Message) -> None:
    text = message.text or ""
    limit = get_settings().max_input_length
    if len(text) > limit:
        await message.answer(too_long_text(limit))
        return

    point = await extract_point(text)
    if point is None:
        await message.answer(NOT_FOUND_TEXT, disable_web_page_preview=True)
        return

    # Координаты не логируем: это персональные данные пользователя.
    logger.info("Точка распознана для user_id=%s", message.from_user and message.from_user.id)
    await message.answer_location(latitude=point.lat, longitude=point.lon)
    await message.answer(format_point_summary(point), disable_web_page_preview=True)


@router.message()
async def handle_other(message: Message) -> None:
    # Фото, стикеры, голосовые и т.п. — бот принимает только текст.
    await message.answer(NOT_SUPPORTED_TEXT, disable_web_page_preview=True)
