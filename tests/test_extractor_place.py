"""Ссылка Google без координат, но с названием места → поиск через геокодер."""

import pytest

from app.extractor import GeocoderUnavailableError, extract_point
from app.models import Point
from app.parsers.geocode import GeocodeError
from tests.test_extractor import FakeFetcher, FakeGeocoder, page


async def test_place_name_goes_to_geocoder() -> None:
    url = "https://www.google.com/maps/place/Chorsu+Bazaar"
    fetcher = FakeFetcher(result=page(url, "<html>"))
    geocoder = FakeGeocoder(point=Point(41.3263, 69.2355, "Chorsu, Tashkent, Uzbekistan"))
    point = await extract_point(url, fetcher, geocoder)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    # Подпись — короткое название из ссылки, а не длинный адрес Nominatim.
    assert point.label == "Chorsu Bazaar"
    assert geocoder.calls == ["Chorsu Bazaar"]


async def test_short_link_uses_name_from_final_url() -> None:
    fetcher = FakeFetcher(result=page("https://www.google.com/maps?q=Tashkent+City", "<html>"))
    geocoder = FakeGeocoder(point=Point(41.31, 69.25))
    point = await extract_point("https://maps.app.goo.gl/AbCdEf", fetcher, geocoder)
    assert point is not None
    assert point.label == "Tashkent City"
    assert geocoder.calls == ["Tashkent City"]


async def test_coordinates_in_html_skip_geocoder() -> None:
    html = "window.APP_INITIALIZATION_STATE=[[[4000.5,69.2355,41.3263],[0,0,0]"
    fetcher = FakeFetcher(result=page("https://www.google.com/maps/place/Chorsu+Bazaar", html))
    geocoder = FakeGeocoder()
    point = await extract_point("https://maps.app.goo.gl/AbCdEf", fetcher, geocoder)
    assert point is not None
    assert geocoder.calls == []


async def test_place_not_found() -> None:
    fetcher = FakeFetcher(result=page("https://www.google.com/maps/place/Nowhere+Land", ""))
    geocoder = FakeGeocoder(point=None)
    assert await extract_point("https://maps.app.goo.gl/x", fetcher, geocoder) is None
    assert geocoder.calls == ["Nowhere Land"]


async def test_place_geocoder_failure() -> None:
    fetcher = FakeFetcher(result=page("https://www.google.com/maps/place/Chorsu", ""))
    geocoder = FakeGeocoder(error=GeocodeError("503"))
    with pytest.raises(GeocoderUnavailableError):
        await extract_point("https://maps.app.goo.gl/x", fetcher, geocoder)


async def test_yandex_link_without_point_skips_geocoder() -> None:
    fetcher = FakeFetcher(result=page("https://yandex.ru/maps/org/x/1/", "<html>"))
    geocoder = FakeGeocoder()
    assert await extract_point("https://yandex.ru/maps/org/x/1/", fetcher, geocoder) is None
    assert geocoder.calls == []
