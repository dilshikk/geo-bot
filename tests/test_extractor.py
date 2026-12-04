from dataclasses import dataclass, field

import pytest

from app.extractor import (
    GeocoderUnavailableError,
    LinkFetchError,
    UnsupportedLinkError,
    extract_point,
)
from app.models import Point
from app.parsers.geocode import GeocodeError
from app.parsers.links import find_link
from app.safe_http import BlockedURLError, FetchError, FetchResult


@dataclass
class FakeFetcher:
    result: FetchResult | None = None
    error: Exception | None = None
    calls: list[str] = field(default_factory=list)

    async def fetch(self, url: str, *, read_body: bool = True) -> FetchResult:
        self.calls.append(url)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


@dataclass
class FakeGeocoder:
    point: Point | None = None
    error: Exception | None = None
    calls: list[str] = field(default_factory=list)

    async def geocode(self, query: str) -> Point | None:
        self.calls.append(query)
        if self.error is not None:
            raise self.error
        return self.point


def page(url: str, text: str = "") -> FetchResult:
    return FetchResult(url=url, status_code=200, text=text, truncated=False)


async def test_coordinates_without_network() -> None:
    fetcher = FakeFetcher()
    point = await extract_point("41.311081, 69.240562", fetcher)
    assert point is not None
    assert fetcher.calls == []


async def test_direct_link_without_network() -> None:
    fetcher = FakeFetcher()
    point = await extract_point("Встречаемся тут: https://yandex.ru/maps/?pt=69.24,41.31.", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.31, 69.24))
    assert fetcher.calls == []


async def test_short_google_link_is_unshortened() -> None:
    fetcher = FakeFetcher(
        result=page("https://www.google.com/maps/place/X/data=!3d41.3263!4d69.2355")
    )
    point = await extract_point("https://maps.app.goo.gl/AbCdEf", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    assert fetcher.calls == ["https://maps.app.goo.gl/AbCdEf"]


async def test_org_page_parsed_from_html() -> None:
    html = (
        '<meta property="og:title" content="Чорсу — Яндекс Карты">'
        '"coordinates":[69.2355,41.3263]'
    )
    fetcher = FakeFetcher(result=page("https://yandex.ru/maps/org/chorsu/1/", html))
    point = await extract_point("https://yandex.ru/maps/org/chorsu/1/", fetcher)
    assert point is not None
    assert point.label == "Чорсу"


async def test_link_without_point_returns_none() -> None:
    fetcher = FakeFetcher(result=page("https://www.google.com/maps/place/Somewhere", "<html>"))
    assert await extract_point("https://maps.app.goo.gl/AbCdEf", fetcher) is None


async def test_plain_text_returns_none() -> None:
    assert await extract_point("Привет", FakeFetcher()) is None


async def test_foreign_link_is_unsupported() -> None:
    fetcher = FakeFetcher()
    with pytest.raises(UnsupportedLinkError):
        await extract_point("https://evil.com/maps/@41.3,69.2", fetcher)
    assert fetcher.calls == []


async def test_blocked_redirect_is_unsupported() -> None:
    with pytest.raises(UnsupportedLinkError):
        await extract_point("https://ya.cc/t/x", FakeFetcher(error=BlockedURLError("x")))


async def test_network_error() -> None:
    with pytest.raises(LinkFetchError):
        await extract_point("https://ya.cc/t/x", FakeFetcher(error=FetchError("timeout")))


async def test_address_goes_to_geocoder() -> None:
    geocoder = FakeGeocoder(point=Point(41.31, 69.24, "Ташкент"))
    point = await extract_point("Ташкент,  Чорсу", FakeFetcher(), geocoder)
    assert point is not None
    assert point.label == "Ташкент"
    assert geocoder.calls == ["Ташкент, Чорсу"]


async def test_greeting_skips_geocoder() -> None:
    geocoder = FakeGeocoder()
    assert await extract_point("Привет", FakeFetcher(), geocoder) is None
    assert geocoder.calls == []


async def test_coords_and_links_skip_geocoder() -> None:
    geocoder = FakeGeocoder()
    await extract_point("41.31, 69.24", FakeFetcher(), geocoder)
    await extract_point("https://yandex.ru/maps/?pt=69.24,41.31", FakeFetcher(), geocoder)
    assert geocoder.calls == []


async def test_geocoder_failure() -> None:
    geocoder = FakeGeocoder(error=GeocodeError("503"))
    with pytest.raises(GeocoderUnavailableError):
        await extract_point("Ташкент", FakeFetcher(), geocoder)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://ya.cc/t/abc", "https://ya.cc/t/abc"),
        ("(https://maps.app.goo.gl/abc)", "https://maps.app.goo.gl/abc"),
        ("смотри «https://goo.gl/maps/abc»!", "https://goo.gl/maps/abc"),
        ("без ссылки", None),
    ],
)
def test_find_link(text: str, expected: str | None) -> None:
    assert find_link(text) == expected
