import pytest

from app.extractor import extract_point
from tests.test_extractor import FakeFetcher, FakeGeocoder, page


async def test_direct_2gis_link_without_network() -> None:
    fetcher = FakeFetcher()
    point = await extract_point("https://2gis.uz/tashkent/geo/7000/69.24,41.31", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.31, 69.24))
    assert fetcher.calls == []


async def test_short_2gis_link_is_unshortened() -> None:
    fetcher = FakeFetcher(result=page("https://2gis.uz/tashkent/firm/7000/69.2355,41.3263"))
    point = await extract_point("https://go.2gis.com/AbCdE", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    assert fetcher.calls == ["https://go.2gis.com/AbCdE"]


async def test_2gis_page_parsed_from_html() -> None:
    html = '<meta property="og:title" content="Чорсу — 2ГИС">{"lon":69.2355,"lat":41.3263}'
    fetcher = FakeFetcher(result=page("https://2gis.uz/tashkent/firm/7000", html))
    point = await extract_point("https://go.2gis.com/AbCdE", fetcher)
    assert point is not None
    assert point.label == "Чорсу"


async def test_2gis_without_point_skips_geocoder() -> None:
    fetcher = FakeFetcher(result=page("https://2gis.uz/tashkent", "<html>"))
    geocoder = FakeGeocoder()
    assert await extract_point("https://go.2gis.com/x", fetcher, geocoder) is None
    assert geocoder.calls == []
