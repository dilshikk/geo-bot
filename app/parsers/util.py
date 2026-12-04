"""Общие помощники парсеров ссылок: разбор пары чисел и метаданных страницы."""

from __future__ import annotations

import html
import re

from app.models import Point, is_valid
from app.parsers.coords import parse_coords

# Строго «число с необязательной дробной частью»: float() принял бы и «1_0», и « nan ».
_NUMBER_RE = re.compile(r"[-+]?\d{1,3}(?:\.\d+)?")
_OG_TITLE_RE = re.compile(
    r"<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"']([^\"']+)[\"']", re.IGNORECASE
)
_META_LOCATION_RE = {
    axis: re.compile(
        rf"<meta[^>]+property=[\"']place:location:{axis}[\"'][^>]+content=[\"']([^\"']+)[\"']",
        re.IGNORECASE,
    )
    for axis in ("latitude", "longitude")
}
_TITLE_SUFFIX_RE = re.compile(
    r"\s*[—–|-]\s*(?:Яндекс[\s\u00a0]?Карты|Yandex[\s\u00a0]Maps|Google[\s\u00a0]"
    r"(?:Maps|Карты)|2ГИС|2GIS|Apple[\s\u00a0]Maps|Карты[\s\u00a0]Apple|Waze|OpenStreetMap)\s*$",
    re.IGNORECASE,
)
MAX_LABEL_LENGTH = 100


def point_from_pair(
    first: str, second: str, *, lon_first: bool = False, label: str | None = None
) -> Point | None:
    """Точка из двух строк-чисел. ``lon_first`` — порядок «долгота, широта» (Яндекс)."""
    first, second = first.strip(), second.strip()
    if not (_NUMBER_RE.fullmatch(first) and _NUMBER_RE.fullmatch(second)):
        return None
    a, b = float(first), float(second)
    lat, lon = (b, a) if lon_first else (a, b)
    if not is_valid(lat, lon):
        return None
    return Point(lat=lat, lon=lon, label=clean_label(label))


def point_from_csv(value: str, *, lon_first: bool = False) -> Point | None:
    """Точка из «a,b[,что-то ещё]» — лишние части (стиль метки и т.п.) игнорируются."""
    parts = value.split(",")
    if len(parts) < 2:
        return None
    return point_from_pair(parts[0], parts[1], lon_first=lon_first)


def clean_label(label: str | None) -> str | None:
    if not label:
        return None
    text = " ".join(label.split())
    if not text:
        return None
    if len(text) > MAX_LABEL_LENGTH:
        text = text[: MAX_LABEL_LENGTH - 1].rstrip() + "…"
    return text


def place_name(value: str) -> str | None:
    """Название места из параметра ссылки. Координаты и строки без букв — не название."""
    text = value.strip()
    if not text or text.startswith("@") or parse_coords(text) is not None:
        return None
    if not any(ch.isalpha() for ch in text):
        return None
    return clean_label(text)


def og_title(page: str) -> str | None:
    """Название места из ``og:title`` без хвоста «— Яндекс Карты», «- Google Maps», «— 2ГИС»."""
    match = _OG_TITLE_RE.search(page)
    if not match:
        return None
    title = _TITLE_SUFFIX_RE.sub("", html.unescape(match.group(1)))
    return clean_label(title)


def meta_location(page: str) -> Point | None:
    """Точка из Open Graph ``place:location:latitude`` / ``longitude`` (Apple Maps и др.)."""
    lat = _META_LOCATION_RE["latitude"].search(page)
    lon = _META_LOCATION_RE["longitude"].search(page)
    if not (lat and lon):
        return None
    return point_from_pair(lat.group(1), lon.group(1))


def with_label(point: Point | None, label: str | None) -> Point | None:
    if point is None or point.label or not label:
        return point
    return Point(lat=point.lat, lon=point.lon, label=label)
