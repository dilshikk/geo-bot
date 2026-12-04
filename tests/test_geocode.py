from collections.abc import Awaitable, Callable

import httpx
import pytest
import respx

from app.parsers.geocode import GeocodeError, NominatimGeocoder, normalize_query, parse_result

URL = "https://nominatim.example/search"
FOUND = [{"lat": "41.3110810", "lon": "69.2405620", "display_name": "Ташкент, Узбекистан"}]


async def _no_sleep(_: float) -> None:
    return None


def make(
    client: httpx.AsyncClient,
    *,
    min_interval: float = 0.0,
    sleep: Callable[[float], Awaitable[None]] = _no_sleep,
) -> NominatimGeocoder:
    return NominatimGeocoder(
        client,
        url=URL,
        user_agent="geo-bot-test/1.0",
        language="ru",
        timeout=5.0,
        min_interval=min_interval,
        sleep=sleep,
    )


@respx.mock
async def test_found_with_label_and_headers() -> None:
    route = respx.get(url__startswith=URL).mock(return_value=httpx.Response(200, json=FOUND))
    async with httpx.AsyncClient() as client:
        point = await make(client).geocode("Ташкент, Амира Темура 107Б")
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.311081, 69.240562))
    assert point.label == "Ташкент, Узбекистан"
    request = route.calls.last.request
    assert request.headers["User-Agent"] == "geo-bot-test/1.0"
    assert request.url.params["q"] == "Ташкент, Амира Темура 107Б"
    assert request.url.params["accept-language"] == "ru"
    assert request.url.params["limit"] == "1"


@respx.mock
async def test_not_found_is_cached() -> None:
    route = respx.get(url__startswith=URL).mock(return_value=httpx.Response(200, json=[]))
    async with httpx.AsyncClient() as client:
        geocoder = make(client)
        assert await geocoder.geocode("Нигдевилль") is None
        assert await geocoder.geocode("НИГДЕВИЛЛЬ") is None
    assert route.call_count == 1


@respx.mock
async def test_found_is_cached() -> None:
    route = respx.get(url__startswith=URL).mock(return_value=httpx.Response(200, json=FOUND))
    async with httpx.AsyncClient() as client:
        geocoder = make(client)
        await geocoder.geocode("Ташкент")
        assert await geocoder.geocode("ташкент") is not None
    assert route.call_count == 1


@respx.mock
async def test_errors_are_not_cached() -> None:
    route = respx.get(url__startswith=URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=FOUND)]
    )
    async with httpx.AsyncClient() as client:
        geocoder = make(client)
        with pytest.raises(GeocodeError):
            await geocoder.geocode("Ташкент")
        assert await geocoder.geocode("Ташкент") is not None
    assert route.call_count == 2


@respx.mock
async def test_network_error() -> None:
    respx.get(url__startswith=URL).mock(side_effect=httpx.ConnectTimeout("timeout"))
    async with httpx.AsyncClient() as client:
        with pytest.raises(GeocodeError):
            await make(client).geocode("Ташкент")


@respx.mock
async def test_invalid_json() -> None:
    respx.get(url__startswith=URL).mock(return_value=httpx.Response(200, text="<html>"))
    async with httpx.AsyncClient() as client:
        with pytest.raises(GeocodeError):
            await make(client).geocode("Ташкент")


@respx.mock
async def test_global_rate_limit_waits_between_requests() -> None:
    respx.get(url__startswith=URL).mock(return_value=httpx.Response(200, json=FOUND))
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    async with httpx.AsyncClient() as client:
        geocoder = make(client, min_interval=1.0, sleep=fake_sleep)
        await geocoder.geocode("Ташкент")
        await geocoder.geocode("Самарканд")
    assert len(delays) == 1
    assert 0 < delays[0] <= 1.0


@pytest.mark.parametrize(
    "data",
    [
        [],
        {},
        ["x"],
        [{"lat": 41.31, "lon": 69.24}],  # числа вместо строк
        [{"lat": "0", "lon": "0"}],  # Null Island
        [{"lat": "91", "lon": "10"}],
    ],
)
def test_parse_result_rejects_bad_data(data: object) -> None:
    assert parse_result(data) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("  Ташкент,   Чорсу ", "Ташкент, Чорсу"),
        ("Привет!", None),
        ("hi", None),
        ("12345", None),
        ("ab", None),
        ("а" * 201, None),
    ],
)
def test_normalize_query(text: str, expected: str | None) -> None:
    assert normalize_query(text) == expected
