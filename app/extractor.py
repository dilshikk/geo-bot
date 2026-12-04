"""Оркестратор: определяет тип ввода и добывает координаты.

Этап 2: только координаты в тексте. Ссылки на карты и геокодирование
адресов подключаются здесь же на этапах 4–5.
"""

from __future__ import annotations

from app.models import Point
from app.parsers.coords import parse_coords


async def extract_point(text: str) -> Point | None:
    return parse_coords(text)
