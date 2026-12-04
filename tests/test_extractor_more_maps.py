import pytest

from app.extractor import extract_point
from app.models import Point
from tests.test_extractor import FakeFetcher, FakeGeocoder, page


@pytest.mark.parametrize(
    "text",
    [
        "https://maps.apple.com/?ll=41.31,69.24",
        "Едем сюда: https://waze.com/ul?ll=41.31%2C69.24&navigate=yes",
        "https://www.openstreetmap.org/?mlat=41.31&mlon=69.24",
    ],
)
async def test_direct_links_without_network(text: str) -> None:
    fetcher = FakeFetcher()
    point = await extract_point(text, fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.31, 69.24))
    assert fetcher.calls == []


async def test_short_apple_link_is_unshortened() -> None:
    fetcher = FakeFetcher(result=page("https://maps.apple.com/place?coordinate=41.3263,69.2355"))
    point = await extract_point("https://maps.apple/p/AbCdEf", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    assert fetcher.calls == ["https://maps.apple/p/AbCdEf"]


async def test_apple_name_goes_to_geocoder() -> None:
    fetcher = FakeFetcher(result=page("https://maps.apple.com/?q=Chorsu", "<html>"))
    geocoder = FakeGeocoder(point=Point(41.3263, 69.2355, "Чорсу, Ташкент"))
    point = await extract_point("https://maps.apple.com/?q=Chorsu", fetcher, geocoder)
    assert point is not None
    assert point.label == "Chorsu"
    assert geocoder.calls == ["Chorsu"]


async def test_short_osm_link_is_unshortened() -> None:
    fetcher = FakeFetcher(result=page("https://www.openstreetmap.org/#map=17/41.3263/69.2355"))
    point = await extract_point("https://osm.org/go/xn8bAx--", fetcher)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
