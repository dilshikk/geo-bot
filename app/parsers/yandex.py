"""Ссылки Яндекс Карт.

У Яндекса порядок координат — «долгота, широта». Приоритет параметров:

1. ``pt`` — метка (может быть несколько через «~», берём первую);
2. ``whatshere[point]`` — «Что здесь?»;
3. ``poi[point]`` — выбранный объект на карте;
4. ``ll`` — центр карты, наименее точный вариант.

Короткие ссылки (``ya.cc``, ``yandex.ru/maps/-/…``) и страницы организаций
(``/maps/org/…``) координат в URL не содержат — их разворачивает
``app.parsers.links``, а точку ищем в итоговом URL или в HTML.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from app.models import Point
from app.parsers.util import og_title, point_from_csv, point_from_pair, with_label
from app.url_guard import is_allowed_host

_POINT_PARAMS = ("pt", "whatshere[point]", "poi[point]", "ll")
_MAP_PATHS = ("/maps", "/navi", "/web-maps")
_SHORT_DOMAINS = ("ya.cc",)
_NUM = r"-?\d{1,3}(?:\.\d+)?"
# Состояние страницы организации: "coordinates":[lon,lat].
_HTML_COORDS_RE = re.compile(rf"\"coordinates\"\s*:\s*\[\s*({_NUM})\s*,\s*({_NUM})\s*\]")


def matches(url: str) -> bool:
    """Ссылка на Яндекс Карты (включая короткие ``ya.cc``)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if not is_allowed_host(host):
        return False
    if any(host == d or host.endswith(f".{d}") for d in _SHORT_DOMAINS):
        return True
    labels = host.split(".")
    if "yandex" not in labels:
        return False
    if labels[0] == "maps":
        return True
    return any(parts.path == p or parts.path.startswith(f"{p}/") for p in _MAP_PATHS)


def parse_url(url: str) -> Point | None:
    params = parse_qs(urlsplit(url).query)
    for name in _POINT_PARAMS:
        for value in params.get(name, []):
            first = value.split("~", 1)[0]
            point = point_from_csv(first, lon_first=True)
            if point is not None:
                return point
    return None


def parse_html(page: str) -> Point | None:
    match = _HTML_COORDS_RE.search(page)
    if not match:
        return None
    point = point_from_pair(match.group(1), match.group(2), lon_first=True)
    return with_label(point, og_title(page))
