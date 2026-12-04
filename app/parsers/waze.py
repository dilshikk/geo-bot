"""Ссылки Waze.

Порядок координат у Waze — «широта, долгота». Приоритет:

1. ``ll=<lat>,<lon>`` / ``latlng=<lat>,<lon>`` — точка (``waze.com/ul?ll=…``);
2. ``to=ll.<lat>,<lon>`` — пункт назначения в ``/live-map/directions``;
3. ``/ul/h<geohash>`` — короткая ссылка «Поделиться» с geohash.

Если координат нет, ``place_query`` отдаёт текст поиска из ``q``.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

from app.models import Point, is_valid
from app.parsers.coords import parse_coords
from app.parsers.util import meta_location, og_title, place_name, with_label
from app.url_guard import is_allowed_host

_POINT_PARAMS = ("ll", "latlng")
_GEOHASH_RE = re.compile(r"^/(?:[a-z]{2}(?:-[A-Z]{2})?/)?ul/h([0-9b-hjkmnp-z]{5,12})/?$")
_GEOHASH_ALPHABET = "0123456789bcdefghjkmnpqrstuvwxyz"
# Geohash из 5 символов — ячейка ~5 км: грубее этого точку не принимаем.
_MIN_GEOHASH_LENGTH = 5


def matches(url: str) -> bool:
    """Ссылка на Waze: ``waze.com``, ``www.waze.com``, ``ul.waze.com``."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return is_allowed_host(host) and (host == "waze.com" or host.endswith(".waze.com"))


def parse_url(url: str) -> Point | None:
    parts = urlsplit(url)
    params = parse_qs(parts.query)
    for name in _POINT_PARAMS:
        for value in params.get(name, []):
            point = parse_coords(value)
            if point is not None:
                return point

    for value in params.get("to", []):
        if value.startswith("ll."):
            point = parse_coords(value.removeprefix("ll."))
            if point is not None:
                return point

    geohash = _GEOHASH_RE.match(unquote(parts.path))
    if geohash:
        return decode_geohash(geohash.group(1))
    return None


def parse_html(page: str) -> Point | None:
    return with_label(meta_location(page), og_title(page))


def place_query(url: str) -> str | None:
    for value in parse_qs(urlsplit(url).query).get("q", []):
        place = place_name(value)
        if place is not None:
            return place
    return None


def decode_geohash(value: str) -> Point | None:
    """Центр ячейки geohash. Некорректная или слишком короткая строка — ``None``."""
    if len(value) < _MIN_GEOHASH_LENGTH:
        return None
    lat_range = [-90.0, 90.0]
    lon_range = [-180.0, 180.0]
    is_lon = True
    for char in value:
        index = _GEOHASH_ALPHABET.find(char)
        if index < 0:
            return None
        for bit in range(4, -1, -1):
            target = lon_range if is_lon else lat_range
            mid = (target[0] + target[1]) / 2
            if index >> bit & 1:
                target[0] = mid
            else:
                target[1] = mid
            is_lon = not is_lon
    lat = round((lat_range[0] + lat_range[1]) / 2, 6)
    lon = round((lon_range[0] + lon_range[1]) / 2, 6)
    if not is_valid(lat, lon):
        return None
    return Point(lat=lat, lon=lon)
