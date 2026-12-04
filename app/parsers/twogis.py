"""Ссылки 2ГИС.

У 2ГИС, как у Яндекса, порядок координат — «долгота, широта». Приоритет:

1. точка в пути: ``/geo/<id>/<lon>,<lat>``, ``/firm/<id>/<lon>,<lat>``
   или ``/geo/<lon>,<lat>`` — выбранный объект;
2. конечная точка маршрута ``/directions/points/<откуда>|<lon>,<lat>;<id>``;
3. ``m=<lon>,<lat>/<zoom>`` — центр карты, наименее точный вариант.

Короткие ``go.2gis.com/…`` разворачивает ``app.parsers.links``; если координат
нет и в итоговом URL, ищем их в HTML (``"lon":…,"lat":…``).
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

from app.models import Point
from app.parsers.util import og_title, point_from_csv, point_from_pair, with_label
from app.url_guard import is_allowed_host

_NUM = r"-?\d{1,3}(?:\.\d+)?"
_OBJECT_RE = re.compile(rf"/(?:geo|firm)/(?:[^/]+/)?({_NUM}),({_NUM})(?:/|$)")
_DIRECTIONS_RE = re.compile(r"/directions/points/([^/]+)")
_ROUTE_POINT_RE = re.compile(rf"({_NUM}),({_NUM})")
_HTML_LON_LAT_RE = re.compile(rf"\"lon\"\s*:\s*({_NUM})\s*,\s*\"lat\"\s*:\s*({_NUM})")
_HTML_LAT_LON_RE = re.compile(rf"\"lat\"\s*:\s*({_NUM})\s*,\s*\"lon\"\s*:\s*({_NUM})")


def matches(url: str) -> bool:
    """Ссылка на 2ГИС: ``2gis.ru``, ``2gis.uz``, ``2gis.kz``, короткие ``go.2gis.com``."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return is_allowed_host(host) and "2gis" in host.split(".")


def parse_url(url: str) -> Point | None:
    parts = urlsplit(url)
    path = unquote(parts.path)

    obj = _OBJECT_RE.search(path)
    if obj:
        point = point_from_pair(obj.group(1), obj.group(2), lon_first=True)
        if point is not None:
            return point

    route = _DIRECTIONS_RE.search(path)
    if route:
        # «откуда|куда»: нужна последняя точка маршрута.
        pairs = _ROUTE_POINT_RE.findall(route.group(1))
        if pairs:
            point = point_from_pair(pairs[-1][0], pairs[-1][1], lon_first=True)
            if point is not None:
                return point

    for value in parse_qs(parts.query).get("m", []):
        point = point_from_csv(value.split("/", 1)[0], lon_first=True)
        if point is not None:
            return point
    return None


def parse_html(page: str) -> Point | None:
    label = og_title(page)
    match = _HTML_LON_LAT_RE.search(page)
    if match:
        point = point_from_pair(match.group(1), match.group(2), lon_first=True)
        if point is not None:
            return with_label(point, label)
    match = _HTML_LAT_LON_RE.search(page)
    if match:
        return with_label(point_from_pair(match.group(1), match.group(2)), label)
    return None
