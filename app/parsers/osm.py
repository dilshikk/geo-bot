"""Ссылки OpenStreetMap.

Порядок координат — «широта, долгота». Приоритет:

1. ``mlat`` / ``mlon`` — метка на карте;
2. ``#map=<zoom>/<lat>/<lon>`` — центр карты, наименее точный вариант.

Короткие ``osm.org/go/…`` разворачивает ``app.parsers.links``. Если координат
нет, ``place_query`` отдаёт текст поиска (``/search?query=…``).
Сервис геокодирования ``nominatim.openstreetmap.org`` ссылкой на карту не считается.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from app.models import Point
from app.parsers.util import meta_location, og_title, place_name, point_from_pair, with_label
from app.url_guard import is_allowed_host

_HOSTS = frozenset(
    {"openstreetmap.org", "www.openstreetmap.org", "osm.org", "www.osm.org"}
)
_NUM = r"-?\d{1,3}(?:\.\d+)?"
_MAP_FRAGMENT_RE = re.compile(rf"(?:^|&)map=\d{{1,2}}(?:\.\d+)?/({_NUM})/({_NUM})(?:&|$)")


def matches(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return is_allowed_host(host) and host in _HOSTS


def parse_url(url: str) -> Point | None:
    parts = urlsplit(url)
    params = parse_qs(parts.query)
    for lat in params.get("mlat", []):
        for lon in params.get("mlon", []):
            point = point_from_pair(lat, lon)
            if point is not None:
                return point

    fragment = _MAP_FRAGMENT_RE.search(parts.fragment)
    if fragment:
        return point_from_pair(fragment.group(1), fragment.group(2))
    return None


def parse_html(page: str) -> Point | None:
    return with_label(meta_location(page), og_title(page))


def place_query(url: str) -> str | None:
    for value in parse_qs(urlsplit(url).query).get("query", []):
        place = place_name(value)
        if place is not None:
            return place
    return None
