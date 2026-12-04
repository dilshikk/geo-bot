"""Поиск ссылки на карту в тексте и получение из неё точки.

Сначала пытаемся достать координаты из самой ссылки, без сети. Если не вышло
(короткая ссылка, страница организации), открываем её через ``SafeFetcher``
и ищем точку в итоговом URL после редиректов, затем в HTML страницы.

Если координат нет нигде, но в ссылке есть название места
(``/maps/place/Чорсу``, ``?q=Чорсу``), возвращаем его — оркестратор найдёт
место через геокодер.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from app.models import Point
from app.parsers import apple, google, osm, twogis, waze, yandex
from app.safe_http import FetchResult

_URL_RE = re.compile(r"https?://[^\s<>\"'«»]+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,;:!?)]}…"


class Provider(Enum):
    YANDEX = "yandex"
    GOOGLE = "google"
    TWOGIS = "2gis"
    APPLE = "apple"
    WAZE = "waze"
    OSM = "osm"


def _no_place(_url: str) -> str | None:
    return None


@dataclass(frozen=True, slots=True)
class _Parser:
    matches: Callable[[str], bool]
    parse_url: Callable[[str], Point | None]
    parse_html: Callable[[str], Point | None]
    place_query: Callable[[str], str | None] = _no_place


_PARSERS: dict[Provider, _Parser] = {
    Provider.YANDEX: _Parser(yandex.matches, yandex.parse_url, yandex.parse_html),
    Provider.GOOGLE: _Parser(
        google.matches, google.parse_url, google.parse_html, google.place_query
    ),
    Provider.TWOGIS: _Parser(twogis.matches, twogis.parse_url, twogis.parse_html),
    Provider.APPLE: _Parser(apple.matches, apple.parse_url, apple.parse_html, apple.place_query),
    Provider.WAZE: _Parser(waze.matches, waze.parse_url, waze.parse_html, waze.place_query),
    Provider.OSM: _Parser(osm.matches, osm.parse_url, osm.parse_html, osm.place_query),
}


@dataclass(frozen=True, slots=True)
class LinkResult:
    """Точка из ссылки или, если её нет, название места для геокодера."""

    point: Point | None = None
    place: str | None = None


class Fetcher(Protocol):
    async def fetch(self, url: str, *, read_body: bool = True) -> FetchResult: ...


def find_link(text: str) -> str | None:
    """Первая http(s)-ссылка в тексте без завершающей пунктуации."""
    match = _URL_RE.search(text)
    if not match:
        return None
    return match.group(0).rstrip(_TRAILING_PUNCTUATION)


def detect_provider(url: str) -> Provider | None:
    for provider, parser in _PARSERS.items():
        if parser.matches(url):
            return provider
    return None


async def resolve_link(url: str, provider: Provider, fetcher: Fetcher) -> Point | None:
    """Точка из ссылки. Сетевые ошибки (``FetchError``) пробрасываются наверх."""
    return (await resolve_link_details(url, provider, fetcher)).point


async def resolve_link_details(url: str, provider: Provider, fetcher: Fetcher) -> LinkResult:
    """Как ``resolve_link``, но без точки отдаёт ещё и название места из ссылки."""
    first = _PARSERS[provider]
    point = first.parse_url(url)
    if point is not None:
        return LinkResult(point=point)

    result = await fetcher.fetch(url)
    # Короткая ссылка может вести на другой сервис — берём парсер итогового URL.
    parser = _PARSERS[detect_provider(result.url) or provider]
    point = parser.parse_url(result.url)
    if point is None and result.text:
        point = parser.parse_html(result.text)
    if point is not None:
        return LinkResult(point=point)
    # Название из итогового URL точнее: короткая ссылка своего названия не содержит.
    return LinkResult(place=parser.place_query(result.url) or first.place_query(url))
