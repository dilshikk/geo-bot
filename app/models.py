"""Общие модели данных."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Point:
    """Точка на карте. lat — широта, lon — долгота (WGS 84)."""

    lat: float
    lon: float
    label: str | None = None


def is_valid(lat: float, lon: float) -> bool:
    """Диапазоны WGS 84; (0, 0) считаем ошибкой распознавания («Null Island»)."""
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    return not (lat == 0.0 and lon == 0.0)
