"""Оркестратор: определяет тип ввода и добывает координаты.

Порядок: координаты в тексте → ссылка на Яндекс Карты / Google Maps →
текстовый адрес через геокодер. Если в ссылке нет координат, но есть
название места, ищем его через тот же геокодер.
"""

from __future__ import annotations

import logging

from app.models import Point
from app.parsers.coords import parse_coords
from app.parsers.geocode import GeocodeError, Geocoder, normalize_query
from app.parsers.links import Fetcher, detect_provider, find_link, resolve_link_details
from app.safe_http import BlockedURLError, FetchError

logger = logging.getLogger(__name__)


class ExtractError(Exception):
    """Ввод распознан, но получить из него точку не удалось."""


class UnsupportedLinkError(ExtractError):
    """Ссылка не на поддерживаемый картографический сервис."""


class LinkFetchError(ExtractError):
    """Ссылку не удалось открыть: сеть, таймаут, редирект на чужой сайт."""


class GeocoderUnavailableError(ExtractError):
    """Геокодер не ответил — адрес проверить не удалось."""


async def extract_point(
    text: str, fetcher: Fetcher, geocoder: Geocoder | None = None
) -> Point | None:
    point = parse_coords(text)
    if point is not None:
        return point

    url = find_link(text)
    if url is not None:
        return await _from_link(url, fetcher, geocoder)
    return await _from_address(text, geocoder)


async def _from_link(url: str, fetcher: Fetcher, geocoder: Geocoder | None) -> Point | None:
    provider = detect_provider(url)
    if provider is None:
        raise UnsupportedLinkError(url)
    try:
        result = await resolve_link_details(url, provider, fetcher)
    except BlockedURLError as exc:
        # Например, короткая ссылка ведёт за пределы белого списка.
        logger.info("Ссылка %s заблокирована: %s", provider.value, exc)
        raise UnsupportedLinkError(url) from exc
    except FetchError as exc:
        logger.info("Не удалось открыть ссылку %s: %s", provider.value, exc)
        raise LinkFetchError(url) from exc

    if result.point is not None or result.place is None:
        return result.point
    point = await _from_address(result.place, geocoder)
    if point is None:
        return None
    # Подпись — название из ссылки: оно короче и понятнее адреса из Nominatim.
    return Point(lat=point.lat, lon=point.lon, label=result.place)


async def _from_address(text: str, geocoder: Geocoder | None) -> Point | None:
    query = normalize_query(text)
    if query is None or geocoder is None:
        return None
    try:
        return await geocoder.geocode(query)
    except GeocodeError as exc:
        # Сам адрес не логируем — это персональные данные.
        logger.warning("Геокодер недоступен: %s", exc)
        raise GeocoderUnavailableError(query) from exc
