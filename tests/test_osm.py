import pytest

from app.parsers import osm

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.openstreetmap.org/?mlat=41.311081&mlon=69.240562#map=17/1.5/2.5",
        "https://www.openstreetmap.org/#map=17/41.311081/69.240562",
        "https://www.openstreetmap.org/#map=17/41.311081/69.240562&layers=H",
        "https://osm.org/?mlat=41.311081&mlon=69.240562",
    ],
)
def test_parse_url(url: str) -> None:
    point = osm.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(TASHKENT)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.openstreetmap.org/",
        "https://www.openstreetmap.org/#map=17/abc/def",
        "https://osm.org/go/xn8bAx--",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert osm.parse_url(url) is None


def test_place_query() -> None:
    assert osm.place_query("https://www.openstreetmap.org/search?query=Chorsu") == "Chorsu"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.openstreetmap.org/", True),
        ("https://osm.org/go/abc", True),
        ("https://nominatim.openstreetmap.org/search?q=x", False),
        ("https://openstreetmap.org.evil.com/", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert osm.matches(url) is expected
