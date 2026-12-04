"""Поиск ссылки на карту в тексте и получение из неё точки.

Сначала пытаемся достать координаты из самой ссылки, без сети. Если не вышло
(короткая ссылка, страница организации), открываем её через ``SafeFetcher``
и ищем точку в итоговом URL после редиректов, затем в HTML страницы.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from app.models import Point
from app.parsers import google, yandex
from app.safe_http import FetchResult

_URL_RE = re.compile(r"https?://[^\s<>\"'«»]+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,;:!?)]}…"


class Provider(Enum):
    YANDEX = "yandex"
    GOOGLE = "google"


@dataclass(frozen=True, slots=True)
class _Parser:
    matches: Callable[[str], bool]
    parse_url: Callable[[str], Point | None]
    parse_html: Callable[[str], Point | None]


_PARSERS: dict[Provider, _Parser] = {
    Provider.YANDEX: _Parser(yandex.matches, yandex.parse_url, yandex.parse_html),
    Provider.GOOGLE: _Parser(google.matches, google.parse_url, google.parse_html),
}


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
    point = _PARSERS[provider].parse_url(url)
    if point is not None:
        return point

    result = await fetcher.fetch(url)
    # Короткая ссылка может вести на другой сервис — берём парсер итогового URL.
    parser = _PARSERS[detect_provider(result.url) or provider]
    point = parser.parse_url(result.url)
    if point is not None:
        return point
    return parser.parse_html(result.text) if result.text else None
