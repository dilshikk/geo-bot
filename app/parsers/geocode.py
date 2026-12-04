"""Геокодирование текстового адреса через Nominatim (OpenStreetMap).

Политика Nominatim: не больше 1 запроса в секунду на всё приложение и
осмысленный User-Agent с контактом. Поэтому:

- общий (не per-user) лимитер: запросы идут строго по одному;
- кэш ответов в памяти на сутки, включая «не найдено»; ошибки не кэшируются;
- адрес Nominatim берётся только из конфига, а не из ввода пользователя,
  поэтому белый список SSRF-защиты здесь не применяется.

Сам адрес не логируем: это персональные данные пользователя.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from typing import Protocol

import httpx
from cachetools import TTLCache

from app.models import Point
from app.parsers.util import point_from_pair

MIN_QUERY_LENGTH = 3
MAX_QUERY_LENGTH = 200
MAX_RESPONSE_BYTES = 200_000
CACHE_SIZE = 1024
CACHE_TTL_SECONDS = 24 * 60 * 60

# Приветствия и служебные слова — не адреса, не тратим на них лимит Nominatim.
_NOT_ADDRESSES = frozenset(
    {
        "привет", "здравствуйте", "здравствуй", "салам", "салют", "хай", "ку",
        "спасибо", "пока", "помощь", "помоги", "ok", "ок", "да", "нет",
        "hello", "hi", "hey", "thanks", "help",
    }
)

Sleep = Callable[[float], Awaitable[None]]


class GeocodeError(Exception):
    """Геокодер недоступен: сеть, таймаут, ошибка сервиса, битый ответ."""


class Geocoder(Protocol):
    async def geocode(self, query: str) -> Point | None: ...


def normalize_query(text: str) -> str | None:
    """Адрес для геокодера или ``None``, если текст на адрес не похож."""
    query = " ".join(text.split())
    if not (MIN_QUERY_LENGTH <= len(query) <= MAX_QUERY_LENGTH):
        return None
    if not any(ch.isalpha() for ch in query):
        return None
    if query.casefold().strip("!?., ") in _NOT_ADDRESSES:
        return None
    return query


class NominatimGeocoder:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        url: str,
        user_agent: str,
        language: str,
        timeout: float,
        min_interval: float = 1.0,
        cache_ttl: float = CACHE_TTL_SECONDS,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._client = client
        self._url = url
        self._user_agent = user_agent
        self._language = language
        self._timeout = timeout
        self._min_interval = min_interval
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._last_request = -math.inf
        # Значение обёрнуто в кортеж, чтобы отличать «не найдено» (None) от промаха кэша.
        self._cache: TTLCache[str, tuple[Point | None]] = TTLCache(
            maxsize=CACHE_SIZE, ttl=cache_ttl
        )

    async def geocode(self, query: str) -> Point | None:
        key = query.casefold()
        hit = self._cache.get(key)
        if hit is not None:
            return hit[0]
        async with self._lock:
            # Пока ждали очередь, такой же запрос мог уже попасть в кэш.
            hit = self._cache.get(key)
            if hit is not None:
                return hit[0]
            await self._wait_turn()
            try:
                point = await self._request(query)
            finally:
                self._last_request = time.monotonic()
            self._cache[key] = (point,)
            return point

    async def _wait_turn(self) -> None:
        delay = self._last_request + self._min_interval - time.monotonic()
        if delay > 0:
            await self._sleep(delay)

    async def _request(self, query: str) -> Point | None:
        params = {
            "q": query,
            "format": "jsonv2",
            "limit": "1",
            "accept-language": self._language,
        }
        try:
            response = await self._client.get(
                self._url,
                params=params,
                headers={"User-Agent": self._user_agent},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise GeocodeError(f"ошибка сети: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise GeocodeError(f"Nominatim ответил {response.status_code}")
        if len(response.content) > MAX_RESPONSE_BYTES:
            raise GeocodeError("слишком большой ответ")
        try:
            data: object = response.json()
        except ValueError as exc:
            raise GeocodeError("некорректный JSON") from exc
        return parse_result(data)


def parse_result(data: object) -> Point | None:
    """Первая точка из ответа ``format=jsonv2``: ``[{"lat": "..", "lon": "..", ...}]``."""
    if not isinstance(data, list) or not data:
        return None
    first = data[0]
    if not isinstance(first, dict):
        return None
    lat, lon, name = first.get("lat"), first.get("lon"), first.get("display_name")
    if not isinstance(lat, str) or not isinstance(lon, str):
        return None
    return point_from_pair(lat, lon, label=name if isinstance(name, str) else None)
