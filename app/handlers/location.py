"""Единый обработчик сообщений.

Этап 1: команды /start и /help и подсказка в ответ на любое сообщение.
Распознавание координат и ссылок появится на следующих этапах.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.utils.formatters import HELP_TEXT, NOT_SUPPORTED_TEXT, START_TEXT

router = Router(name="location")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(START_TEXT, disable_web_page_preview=True)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, disable_web_page_preview=True)


@router.message(F.text)
async def handle_text(message: Message) -> None:
    # Заглушка: извлечение координат будет добавлено на этапе 2.
    await message.answer(NOT_SUPPORTED_TEXT, disable_web_page_preview=True)


@router.message()
async def handle_other(message: Message) -> None:
    # Фото, стикеры, голосовые и т.п. — бот принимает только текст.
    await message.answer(NOT_SUPPORTED_TEXT, disable_web_page_preview=True)
