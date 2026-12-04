import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest

from app.safe_http import FetchError, SafeFetcher, build_client


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with build_client(5) as c:
        yield c


async def test_total_timeout_becomes_fetch_error(client: httpx.AsyncClient) -> None:
    # Регрессия: на Python 3.10 нет asyncio.timeout — бот падал с AttributeError.
    async def slow_resolver(host: str, port: int) -> list[str]:
        await asyncio.sleep(1)
        return ["93.184.216.34"]

    fetcher = SafeFetcher(client, max_bytes=1000, total_timeout=0.05, resolver=slow_resolver)
    with pytest.raises(FetchError, match="время ожидания"):
        await fetcher.fetch("https://yandex.ru/maps")
