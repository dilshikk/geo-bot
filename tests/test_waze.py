import pytest

from app.parsers import waze

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    "url",
    [
        "https://waze.com/ul?ll=41.311081%2C69.240562&navigate=yes",
        "https://www.waze.com/ul?ll=41.311081,69.240562&zoom=17",
        "https://www.waze.com/live-map/directions?to=ll.41.311081%2C69.240562",
        "https://ul.waze.com/ul?latlng=41.311081,69.240562",
    ],
)
def test_parse_url(url: str) -> None:
    point = waze.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(TASHKENT)


def test_geohash_share_link() -> None:
    # tx35p87qq — geohash точки 41.311081, 69.240562 (ячейка ~5 м).
    point = waze.parse_url("https://waze.com/ul/htx35p87qq")
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(TASHKENT, abs=1e-3)


def test_decode_geohash_reference() -> None:
    # Пример из описания geohash: u4pruydqqvj → 57.64911, 10.40744.
    point = waze.decode_geohash("u4pruydqqvj")
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((57.64911, 10.40744), abs=1e-4)


@pytest.mark.parametrize("value", ["u4pr", "u4pra!", "aaaaa"])
def test_decode_geohash_rejects_bad_input(value: str) -> None:
    assert waze.decode_geohash(value) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://waze.com/ul?q=Chorsu",
        "https://www.waze.com/live-map",
        "https://waze.com/ul?ll=0,0",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert waze.parse_url(url) is None


def test_place_query() -> None:
    assert waze.place_query("https://waze.com/ul?q=Chorsu%20Bazaar") == "Chorsu Bazaar"
    assert waze.place_query("https://waze.com/ul?q=41.3,69.2") is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://waze.com/ul?ll=1,2", True),
        ("https://www.waze.com/live-map", True),
        ("https://waze.com.evil.com/", False),
        ("https://notwaze.com/", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert waze.matches(url) is expected
