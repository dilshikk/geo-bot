import pytest

from app.parsers import apple

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    "url",
    [
        "https://maps.apple.com/place?coordinate=41.311081,69.240562&name=Chorsu",
        "https://maps.apple.com/?ll=41.311081,69.240562&q=Dropped%20Pin",
        "https://maps.apple.com/?daddr=41.311081,69.240562",
        "https://maps.apple.com/?q=Chorsu&sll=41.311081,69.240562",
    ],
)
def test_parse_url(url: str) -> None:
    point = apple.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(TASHKENT)


def test_coordinate_beats_search_center() -> None:
    point = apple.parse_url("https://maps.apple.com/?sll=1.5,2.5&coordinate=41.311081,69.240562")
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(TASHKENT)


def test_label_from_name() -> None:
    point = apple.parse_url("https://maps.apple.com/place?coordinate=41.3,69.2&name=Chorsu+Bazaar")
    assert point is not None
    assert point.label == "Chorsu Bazaar"


@pytest.mark.parametrize(
    "url",
    [
        "https://maps.apple.com/?q=Chorsu",
        "https://maps.apple.com/?ll=0,0",
        "https://maps.apple/p/AbCdEf",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert apple.parse_url(url) is None


def test_place_query() -> None:
    assert apple.place_query("https://maps.apple.com/?q=Chorsu+Bazaar") == "Chorsu Bazaar"
    assert apple.place_query("https://maps.apple.com/?address=Tashkent") == "Tashkent"
    assert apple.place_query("https://maps.apple.com/?ll=41.3,69.2") is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://maps.apple.com/?q=x", True),
        ("https://maps.apple/p/abc", True),
        ("https://apple.com/maps", False),
        ("https://maps.apple.com.evil.com/", False),
        ("https://evilmaps.apple/", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert apple.matches(url) is expected


def test_parse_html() -> None:
    page = (
        '<meta property="og:title" content="Chorsu — Apple Maps">'
        '<meta property="place:location:latitude" content="41.3263">'
        '<meta property="place:location:longitude" content="69.2355">'
    )
    point = apple.parse_html(page)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    assert point.label == "Chorsu"


def test_parse_html_without_coordinates() -> None:
    assert apple.parse_html("<html>Apple Maps</html>") is None
