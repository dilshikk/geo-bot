import pytest

from app.parsers import twogis

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://2gis.uz/tashkent/geo/70000001234567/69.240562,41.311081", TASHKENT),
        ("https://2gis.ru/tashkent/firm/70000001234567/69.240562,41.311081", TASHKENT),
        ("https://2gis.ru/geo/69.240562,41.311081", TASHKENT),
        ("https://2gis.uz/tashkent/geo/70000001/69.240562%2C41.311081?m=1.5%2C1.5%2F10", TASHKENT),
        ("https://2gis.ru/tashkent?m=69.240562%2C41.311081%2F16", TASHKENT),
        ("https://2gis.kz/almaty?m=69.240562,41.311081/16.5", TASHKENT),
        (
            "https://2gis.uz/tashkent/directions/points/"
            "69.1%2C41.1%3B70000001%7C69.240562%2C41.311081%3B70000002",
            TASHKENT,
        ),
    ],
)
def test_parse_url(url: str, expected: tuple[float, float]) -> None:
    point = twogis.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(expected)


@pytest.mark.parametrize(
    "url",
    [
        "https://2gis.ru/tashkent",
        "https://2gis.ru/tashkent/firm/70000001234567",
        "https://2gis.ru/tashkent?m=abc",
        "https://2gis.ru/tashkent?m=0,0/10",
        "https://go.2gis.com/AbCdE",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert twogis.parse_url(url) is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://2gis.ru/tashkent", True),
        ("https://2gis.uz/", True),
        ("https://go.2gis.com/AbCdE", True),
        ("https://2gis.evil.ru/", False),
        ("https://my2gis.ru/", False),
        ("https://yandex.ru/maps/", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert twogis.matches(url) is expected


def test_parse_html_lon_lat() -> None:
    page = (
        '<meta property="og:title" content="Чорсу, рынок — 2ГИС">'
        '<script>{"point":{"lon":69.235501,"lat":41.326312}}</script>'
    )
    point = twogis.parse_html(page)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.326312, 69.235501))
    assert point.label == "Чорсу, рынок"


def test_parse_html_lat_lon() -> None:
    point = twogis.parse_html('{"lat":41.326312,"lon":69.235501}')
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.326312, 69.235501))


def test_parse_html_without_coordinates() -> None:
    assert twogis.parse_html("<html>2ГИС</html>") is None
