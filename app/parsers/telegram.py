"""Геопозиция, которую пользователь отправил средствами Telegram."""

from __future__ import annotations

from app.models import Point, is_valid
from app.parsers.util import clean_label


def point_from_location(
    latitude: float, longitude: float, title: str | None = None
) -> Point | None:
    """Точка из ``message.location`` (и ``message.venue.title`` для места)."""
    if not is_valid(latitude, longitude):
        return None
    return Point(lat=latitude, lon=longitude, label=clean_label(title))
