"""Безопасный HTTP-клиент для разворачивания коротких ссылок и чтения страниц карт.

- каждый URL (включая промежуточные редиректы) проходит ``check_url``;
- все IP-адреса хоста после DNS-резолва должны быть публичными;
- редиректы обрабатываются вручную, не больше ``max_redirects``;
- тело читается потоково и обрезается на ``max_bytes``;
- общий таймаут на всю цепочку запросов.

Остаточный риск DNS rebinding (httpx резолвит хост повторно при соединении)
неэксплуатируем: в белом списке только домены Яндекса, Google и 2ГИС,
DNS которых атакующий не контролирует. Проверка IP — дополнительный барьер.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx

from app.url_guard import UnsafeURLError, check_url, is_public_ip

MAX_REDIRECTS = 5
USER_AGENT = "Mozilla/5.0 (compatible; geo-bot/0.1; +https://github.com/dilshikk/geo-bot)"
_REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})

Resolver = Callable[[str, int], Awaitable[list[str]]]


class FetchError(Exception):
    """Не удалось получить страницу: сеть, таймаут, слишком много редиректов."""


class BlockedURLError(FetchError):
    """URL или адрес хоста запрещены политикой SSRF-защиты."""


@dataclass(frozen=True, slots=True)
class FetchResult:
    url: str  # итоговый URL после всех редиректов
    status_code: int
    text: str
    truncated: bool


async def resolve_host(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return sorted({str(info[4][0]) for info in infos})


def build_client(timeout_seconds: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        follow_redirects=False,  # редиректы проверяем сами, по одному
        timeout=httpx.Timeout(timeout_seconds),
        headers={"User-Agent": USER_AGENT, "Accept-Language": "ru,en;q=0.8"},
        # Не берём прокси и прочие настройки из окружения.
        trust_env=False,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )


class SafeFetcher:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        max_bytes: int,
        total_timeout: float,
        max_redirects: int = MAX_REDIRECTS,
        resolver: Resolver = resolve_host,
    ) -> None:
        self._client = client
        self._max_bytes = max_bytes
        self._total_timeout = total_timeout
        self._max_redirects = max_redirects
        self._resolver = resolver

    async def fetch(self, url: str, *, read_body: bool = True) -> FetchResult:
        """GET с проверкой каждого шага. ``read_body=False`` — только развернуть ссылку."""
        try:
            # wait_for, а не asyncio.timeout: тот появился только в Python 3.11.
            return await asyncio.wait_for(
                self._fetch(url, read_body=read_body), timeout=self._total_timeout
            )
        # До 3.11 asyncio.TimeoutError не совпадает со встроенным TimeoutError.
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise FetchError("превышено время ожидания") from exc
        except httpx.HTTPError as exc:
            raise FetchError(f"ошибка сети: {type(exc).__name__}") from exc

    async def _fetch(self, url: str, *, read_body: bool) -> FetchResult:
        current = url
        for _ in range(self._max_redirects + 1):
            await self._ensure_safe(current)
            async with self._client.stream("GET", current) as response:
                if response.status_code in _REDIRECT_CODES:
                    location = response.headers.get("location")
                    if not location:
                        raise FetchError("редирект без заголовка Location")
                    current = urljoin(str(response.url), location)
                    continue
                text, truncated = ("", False)
                if read_body:
                    text, truncated = await self._read_limited(response)
                return FetchResult(
                    url=str(response.url),
                    status_code=response.status_code,
                    text=text,
                    truncated=truncated,
                )
        raise FetchError("слишком много редиректов")

    async def _ensure_safe(self, url: str) -> None:
        try:
            target = check_url(url)
        except UnsafeURLError as exc:
            raise BlockedURLError(str(exc)) from exc
        try:
            addresses = await self._resolver(target.host, target.port)
        except OSError as exc:
            raise FetchError(f"не удалось найти хост '{target.host}'") from exc
        if not addresses:
            raise FetchError(f"не удалось найти хост '{target.host}'")
        # Все адреса, иначе соединение может уйти на приватный.
        if not all(is_public_ip(addr) for addr in addresses):
            raise BlockedURLError(f"хост '{target.host}' указывает на непубличный адрес")

    async def _read_limited(self, response: httpx.Response) -> tuple[str, bool]:
        chunks: list[bytes] = []
        size = 0
        truncated = False
        async for chunk in response.aiter_bytes():
            remaining = self._max_bytes - size
            if len(chunk) >= remaining:
                chunks.append(chunk[:remaining])
                truncated = len(chunk) > remaining
                break
            chunks.append(chunk)
            size += len(chunk)
        encoding = response.charset_encoding or "utf-8"
        try:
            return b"".join(chunks).decode(encoding, errors="replace"), truncated
        except LookupError:  # неизвестная кодировка в заголовке
            return b"".join(chunks).decode("utf-8", errors="replace"), truncated
