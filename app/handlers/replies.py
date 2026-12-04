"""Общие ответы бота для личных и групповых чатов."""

from __future__ import annotations

from aiogram.types import Message

from app.extractor import (
    ExtractError,
    GeocoderUnavailableError,
    LinkFetchError,
    UnsupportedLinkError,
)
from app.models import Point
from app.utils.formatters import (
    GEOCODE_FAILED_TEXT,
    LINK_FETCH_FAILED_TEXT,
    NOT_FOUND_TEXT,
    UNSUPPORTED_LINK_TEXT,
    format_point_summary,
)
from app.utils.keyboards import point_keyboard


def error_text(exc: ExtractError) -> str:
    if isinstance(exc, UnsupportedLinkError):
        return UNSUPPORTED_LINK_TEXT
    if isinstance(exc, LinkFetchError):
        return LINK_FETCH_FAILED_TEXT
    if isinstance(exc, GeocoderUnavailableError):
        return GEOCODE_FAILED_TEXT
    return NOT_FOUND_TEXT


async def send_point(message: Message, point: Point, *, as_reply: bool = False) -> None:
    """Точка с кнопками карт и сводка с координатами.

    Кнопки — под самой точкой: при пересылке точки они уходят вместе с ней.
    В группе точка идёт ответом (reply), чтобы было видно, к чему она относится.
    """
    keyboard = point_keyboard(point)
    if as_reply:
        await message.reply_location(
            latitude=point.lat, longitude=point.lon, reply_markup=keyboard
        )
    else:
        await message.answer_location(
            latitude=point.lat, longitude=point.lon, reply_markup=keyboard
        )
    await message.answer(format_point_summary(point))
