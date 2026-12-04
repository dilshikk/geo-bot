"""Оркестратор: определяет тип ввода и добывает координаты.

Порядок: координаты в тексте → ссылка на Яндекс Карты / Google Maps.
Геокодирование адресов подключается здесь же на этапе 5.
"""

from __future__ import annotations

import logging

from app.models import Point
from app.parsers.coords import parse_coords
from app.parsers.links import Fetcher, detect_provider, find_link, resolve_link
from app.safe_http import BlockedURLError, FetchError

logger = logging.getLogger(__name__)


class ExtractError(Exception):
    """Ввод распознан как ссылка, но получить из неё точку не удалось."""


class UnsupportedLinkError(ExtractError):
    """Ссылка не на поддерживаемый картографический сервис."""


class LinkFetchError(ExtractError):
    """Ссылку не удалось открыть: сеть, таймаут, редирект на чужой сайт."""


async def extract_point(text: str, fetcher: Fetcher) -> Point | None:
    point = parse_coords(text)
    if point is not None:
        return point

    url = find_link(text)
    if url is None:
        return None
    provider = detect_provider(url)
    if provider is None:
        raise UnsupportedLinkError(url)
    try:
        return await resolve_link(url, provider, fetcher)
    except BlockedURLError as exc:
        # Например, короткая ссылка ведёт за пределы белого списка.
        logger.info("Ссылка %s заблокирована: %s", provider.value, exc)
        raise UnsupportedLinkError(url) from exc
    except FetchError as exc:
        logger.info("Не удалось открыть ссылку %s: %s", provider.value, exc)
        raise LinkFetchError(url) from exc
