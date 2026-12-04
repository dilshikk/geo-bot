from collections.abc import AsyncIterator

import httpx
import pytest
import respx

from app.safe_http import BlockedURLError, FetchError, SafeFetcher, build_client

PUBLIC = ["93.184.216.34"]


async def public_resolver(host: str, port: int) -> list[str]:
    return PUBLIC


async def private_resolver(host: str, port: int) -> list[str]:
    return ["93.184.216.34", "10.0.0.5"]


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with build_client(5) as c:
        yield c


def make(client: httpx.AsyncClient, **kwargs: object) -> SafeFetcher:
    params: dict[str, object] = {"max_bytes": 1000, "total_timeout": 5, "resolver": public_resolver}
    params.update(kwargs)
    return SafeFetcher(client, **params)  # type: ignore[arg-type]


@respx.mock
async def test_follows_safe_redirects(client: httpx.AsyncClient) -> None:
    respx.get("https://maps.app.goo.gl/abc").respond(
        302, headers={"Location": "https://www.google.com/maps/place/@41.31,69.24,17z"}
    )
    respx.get("https://www.google.com/maps/place/@41.31,69.24,17z").respond(200, text="ok")
    result = await make(client).fetch("https://maps.app.goo.gl/abc")
    assert result.url == "https://www.google.com/maps/place/@41.31,69.24,17z"
    assert result.text == "ok"


@respx.mock
async def test_relative_redirect(client: httpx.AsyncClient) -> None:
    respx.get("https://yandex.ru/a").respond(301, headers={"Location": "/maps/?pt=1,2"})
    respx.get("https://yandex.ru/maps/?pt=1,2").respond(200, text="")
    result = await make(client).fetch("https://yandex.ru/a", read_body=False)
    assert result.url == "https://yandex.ru/maps/?pt=1,2"


@respx.mock
async def test_blocks_redirect_to_foreign_host(client: httpx.AsyncClient) -> None:
    respx.get("https://goo.gl/maps/x").respond(302, headers={"Location": "http://127.0.0.1/admin"})
    internal = respx.get("http://127.0.0.1/admin").respond(200)
    with pytest.raises(BlockedURLError):
        await make(client).fetch("https://goo.gl/maps/x")
    assert not internal.called


@respx.mock
async def test_blocks_host_resolving_to_private_ip(client: httpx.AsyncClient) -> None:
    route = respx.get("https://yandex.ru/maps").respond(200)
    with pytest.raises(BlockedURLError):
        await make(client, resolver=private_resolver).fetch("https://yandex.ru/maps")
    assert not route.called


async def test_blocks_non_allowlisted_url(client: httpx.AsyncClient) -> None:
    with pytest.raises(BlockedURLError):
        await make(client).fetch("https://evil.com/")


@respx.mock
async def test_too_many_redirects(client: httpx.AsyncClient) -> None:
    respx.get("https://yandex.ru/loop").respond(302, headers={"Location": "/loop"})
    with pytest.raises(FetchError):
        await make(client, max_redirects=3).fetch("https://yandex.ru/loop")


@respx.mock
async def test_body_is_truncated(client: httpx.AsyncClient) -> None:
    respx.get("https://yandex.ru/big").respond(200, content=b"a" * 5000)
    result = await make(client, max_bytes=100).fetch("https://yandex.ru/big")
    assert len(result.text) == 100
    assert result.truncated


@respx.mock
async def test_network_error_wrapped(client: httpx.AsyncClient) -> None:
    respx.get("https://yandex.ru/down").mock(side_effect=httpx.ConnectError("boom"))
    with pytest.raises(FetchError):
        await make(client).fetch("https://yandex.ru/down")


async def test_dns_failure_wrapped(client: httpx.AsyncClient) -> None:
    async def failing(host: str, port: int) -> list[str]:
        raise OSError("no such host")

    with pytest.raises(FetchError):
        await make(client, resolver=failing).fetch("https://yandex.ru/maps")
