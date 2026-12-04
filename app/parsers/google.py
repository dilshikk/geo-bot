"""Ссылки Google Maps.

Порядок поиска точки в URL:

1. ``!3d<lat>!4d<lon>`` в ``data=`` — точная метка места;
2. координаты в пути ``/maps/place/<lat,lon>/`` или ``/maps/search/<lat,lon>``
   (в т.ч. в формате DMS, как Google пишет «брошенную» метку);
3. координаты в параметрах ``q``, ``query``, ``ll``, ``destination``, ``daddr``
   (``q=loc:41.31,69.24`` тоже) — это искомая точка, а не центр экрана;
4. ``/@<lat>,<lon>,<zoom>z`` — центр карты, наименее точный вариант.

Страница согласия ``consent.google.*`` хранит исходную ссылку в ``continue`` —
разбираем её, не делая запроса. Короткие ``maps.app.goo.gl`` / ``goo.gl/maps``
разворачивает ``app.parsers.links``; если координат нет и в итоговом URL,
ищем их в HTML (картинка ``staticmap`` и ``APP_INITIALIZATION_STATE``).

Если координат нет совсем, ``place_query`` отдаёт название места из ссылки
(``/maps/place/Chorsu+Bazaar``, ``?q=Tashkent``) для поиска через геокодер.
"""

from __future__ import annotations

import html
import re
from urllib.parse import parse_qs, unquote_plus, urlsplit

from app.models import Point
from app.parsers.coords import parse_coords
from app.parsers.util import clean_label, og_title, point_from_pair, with_label
from app.url_guard import is_allowed_host

_NUM = r"-?\d{1,3}(?:\.\d+)?"
_PIN_RE = re.compile(rf"!3d({_NUM})!4d({_NUM})")
_AT_RE = re.compile(rf"/@({_NUM}),({_NUM})")
_QUERY_PARAMS = ("q", "query", "ll", "destination", "daddr")
_PATH_RE = re.compile(r"^/maps/(?:place|search|dir)/([^/]+)")
_STATIC_MAP_RE = re.compile(rf"(markers|center)=({_NUM})(?:%2C|,)({_NUM})", re.IGNORECASE)
# [[[высота, долгота, широта] — центр карты в состоянии приложения.
_APP_STATE_RE = re.compile(
    rf"APP_INITIALIZATION_STATE=\[\[\[\s*-?[\d.]+(?:e[-+]?\d+)?\s*,\s*({_NUM})\s*,\s*({_NUM})\s*\]"
)
_PLACE_RE = re.compile(r"^/maps/place/([^/]+)")
_SHORT_HOSTS = frozenset({"maps.app.goo.gl"})


def matches(url: str) -> bool:
    """Ссылка на Google Maps (включая короткие ``maps.app.goo.gl`` и ``goo.gl/maps``)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if not is_allowed_host(host):
        return False
    if host in _SHORT_HOSTS:
        return True
    if host == "goo.gl":
        return parts.path.startswith("/maps")
    labels = host.split(".")
    if "google" not in labels:
        return False
    if labels[0] in {"maps", "consent"}:
        return True
    return parts.path == "/maps" or parts.path.startswith("/maps/")


def parse_url(url: str, *, _depth: int = 0) -> Point | None:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    params = parse_qs(parts.query)

    if host.startswith("consent.") and _depth == 0:
        for target in params.get("continue", []):
            if matches(target):
                return parse_url(target, _depth=1)
        return None

    path = unquote_plus(parts.path)
    label = _place_label(path)

    pin = list(_PIN_RE.finditer(url))
    if pin:
        # В data= бывает несколько пар; последняя — само место.
        point = point_from_pair(pin[-1].group(1), pin[-1].group(2), label=label)
        if point is not None:
            return point

    path_match = _PATH_RE.match(path)
    if path_match:
        point = parse_coords(path_match.group(1))
        if point is not None:
            return point

    for name in _QUERY_PARAMS:
        for value in params.get(name, []):
            point = parse_coords(value.removeprefix("loc:").strip())
            if point is not None:
                return point

    at = _AT_RE.search(path)
    if at:
        return point_from_pair(at.group(1), at.group(2), label=label)
    return None


def parse_html(page: str) -> Point | None:
    label = og_title(page)
    found = {m.group(1).lower(): m for m in _STATIC_MAP_RE.finditer(html.unescape(page))}
    for key in ("markers", "center"):
        match = found.get(key)
        if match:
            point = point_from_pair(match.group(2), match.group(3))
            if point is not None:
                return with_label(point, label)
    state = _APP_STATE_RE.search(page)
    if state:
        return with_label(point_from_pair(state.group(2), state.group(1)), label)
    return None


def _place_label(path: str) -> str | None:
    """Название из ``/maps/place/<Название>/…``, если это не координаты."""
    match = _PLACE_RE.match(path)
    if not match:
        return None
    name = match.group(1)
    # «/maps/place/@41.31,69.24,17z» — это центр карты, а не название.
    if name.startswith("@") or parse_coords(name) is not None:
        return None
    return clean_label(name)


_NAME_PARAMS = ("q", "query", "destination", "daddr")
_NAME_PATH_RE = re.compile(r"^/maps/(?:place|search)/([^/]+)")


def place_query(url: str, *, _depth: int = 0) -> str | None:
    """Название места из ссылки без координат — для поиска через геокодер.

    Берём ``/maps/place/<Название>``, ``/maps/search/<текст>`` или текстовое
    значение ``q``/``query``/``destination``/``daddr``. Координаты названием не считаем.
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    params = parse_qs(parts.query)

    if host.startswith("consent.") and _depth == 0:
        for target in params.get("continue", []):
            if matches(target):
                return place_query(target, _depth=1)
        return None

    path_match = _NAME_PATH_RE.match(unquote_plus(parts.path))
    candidates = [path_match.group(1)] if path_match else []
    for name in _NAME_PARAMS:
        candidates.extend(params.get(name, []))
    for candidate in candidates:
        place = _as_place_name(candidate)
        if place is not None:
            return place
    return None


def _as_place_name(value: str) -> str | None:
    text = value.removeprefix("loc:").strip()
    if not text or text.startswith("@") or parse_coords(text) is not None:
        return None
    if not any(ch.isalpha() for ch in text):
        return None
    return clean_label(text)
