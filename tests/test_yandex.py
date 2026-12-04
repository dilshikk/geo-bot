import pytest

from app.parsers import yandex

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://yandex.ru/maps/?pt=69.240562,41.311081&z=17&l=map", TASHKENT),
        # pt важнее ll (центра карты), берём первую метку из нескольких
        ("https://yandex.ru/maps/?ll=69.1,41.1&pt=69.240562,41.311081,pm2rdm~70.1,42.1", TASHKENT),
        ("https://yandex.uz/maps/10335/tashkent/?ll=69.240562%2C41.311081&z=16", TASHKENT),
        (
            "https://yandex.ru/maps/?whatshere%5Bpoint%5D=69.240562%2C41.311081"
            "&whatshere%5Bzoom%5D=17&ll=1.5,1.5",
            TASHKENT,
        ),
        ("https://yandex.ru/maps/?poi%5Bpoint%5D=69.240562%2C41.311081&ll=1.5,1.5", TASHKENT),
        ("https://maps.yandex.ru/?pt=69.240562,41.311081", TASHKENT),
    ],
)
def test_parse_url(url: str, expected: tuple[float, float]) -> None:
    point = yandex.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(expected)


@pytest.mark.parametrize(
    "url",
    [
        "https://yandex.ru/maps/org/chorsu/123456/",
        "https://yandex.ru/maps/?pt=abc,def",
        "https://yandex.ru/maps/?pt=0,0",
        "https://yandex.ru/maps/?pt=69.24",
        "https://yandex.ru/maps/?pt=200.5,95.1",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert yandex.parse_url(url) is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://ya.cc/t/abc", True),
        ("https://yandex.ru/maps/-/CDabc", True),
        ("https://yandex.kz/maps/org/1/", True),
        ("https://maps.yandex.ru/?ll=1,2", True),
        ("https://yandex.ru/navi/?ll=1,2", True),
        ("https://yandex.ru/search/?text=maps", False),
        ("https://yandex.ru/mapsfoo", False),
        ("https://yandex.ru.evil.com/maps/", False),
        ("https://www.google.com/maps", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert yandex.matches(url) is expected


def test_parse_html_org_page() -> None:
    page = (
        '<meta property="og:title" content="Чорсу &mdash; Яндекс Карты">'
        '<script>{"type":"Point","coordinates":[69.235501,41.326312]}</script>'
    )
    point = yandex.parse_html(page)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.326312, 69.235501))
    assert point.label == "Чорсу"


def test_parse_html_without_coordinates() -> None:
    assert yandex.parse_html("<html><title>Яндекс Карты</title></html>") is None
