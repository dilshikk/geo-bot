"""Inline-клавиатуры: кнопки «Открыть в …» под точкой на карте."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.models import Point
from app.utils.formatters import (
    apple_maps_url,
    google_maps_url,
    twogis_url,
    waze_url,
    yandex_maps_url,
)


def point_keyboard(point: Point) -> InlineKeyboardMarkup:
    """Две строки URL-кнопок: основные карты региона, затем Apple Maps и Waze."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Google Maps", url=google_maps_url(point)),
                InlineKeyboardButton(text="Яндекс Карты", url=yandex_maps_url(point)),
                InlineKeyboardButton(text="2ГИС", url=twogis_url(point)),
            ],
            [
                InlineKeyboardButton(text="Apple Maps", url=apple_maps_url(point)),
                InlineKeyboardButton(text="Waze", url=waze_url(point)),
            ],
        ]
    )
