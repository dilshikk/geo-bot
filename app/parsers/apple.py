"""Ссылки Apple Maps.

Порядок координат у Apple — «широта, долгота». Приоритет параметров:

1. ``coordinate`` — точка места (``/place?coordinate=41.31,69.24&name=…``);
2. ``ll`` — метка;
3. ``daddr`` / ``q``, если в них координаты — пункт назначения или поиск;
4. ``sll`` / ``center`` — центр поиска или карты, наименее точный вариант.

Короткие ``maps.apple/p/…`` разворачивает ``app.parsers.links``; в HTML
точку берём из Open Graph ``place:location:*``. Если координат нет,
``place_query`` отдаёт название (``name``, ``q``, ``address``, ``daddr``).
"""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from app.models import Point
from app.parsers.coords import parse_coords
from app.parsers.util import clean_label, meta_location, og_title, place_name, with_label
from app.url_guard import is_allowed_host

_POINT_PARAMS = ("coordinate", "ll", "daddr", "q", "sll", "center")
_NAME_PARAMS = ("name", "q", "address", "daddr")
_HOSTS = frozenset({"maps.apple.com", "maps.apple"})


def matches(url: str) -> bool:
    """Ссылка на Apple Maps: ``maps.apple.com`` или короткая ``maps.apple/p/…``."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return is_allowed_host(host) and host in _HOSTS


def parse_url(url: str) -> Point | None:
    params = parse_qs(urlsplit(url).query)
    label = _label(params)
    for name in _POINT_PARAMS:
        for value in params.get(name, []):
            point = parse_coords(value)
            if point is not None:
                return with_label(point, label)
    return None


def parse_html(page: str) -> Point | None:
    return with_label(meta_location(page), og_title(page))


def place_query(url: str) -> str | None:
    params = parse_qs(urlsplit(url).query)
    for name in _NAME_PARAMS:
        for value in params.get(name, []):
            place = place_name(value)
            if place is not None:
                return place
    return None


def _label(params: dict[str, list[str]]) -> str | None:
    names = params.get("name") or params.get("q") or []
    for value in names:
        if parse_coords(value) is None:
            return clean_label(value)
    return None
