import pytest

from app.parsers import google

TASHKENT = (41.311081, 69.240562)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        # !3d!4d — точная метка, важнее центра карты /@
        (
            "https://www.google.com/maps/place/Amir+Temur+Square/@41.3,69.27,17z/"
            "data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d41.311081!4d69.240562!16s",
            TASHKENT,
        ),
        ("https://www.google.com/maps/@41.311081,69.240562,15z", TASHKENT),
        ("https://maps.google.com/?q=41.311081,69.240562", TASHKENT),
        ("https://www.google.com/maps?q=loc:41.311081,69.240562", TASHKENT),
        ("https://www.google.com/maps/search/?api=1&query=41.311081%2C69.240562", TASHKENT),
        ("https://www.google.com/maps/search/41.311081,+69.240562?entry=tts", TASHKENT),
        ("https://www.google.com/maps/dir/?api=1&destination=41.311081,69.240562", TASHKENT),
        # q= — искомая точка, важнее центра карты
        ("https://www.google.ru/maps/@1.5,1.5,10z?q=41.311081,69.240562", TASHKENT),
        (
            "https://www.google.com/maps/place/41%C2%B018'40.0%22N+69%C2%B014'26.0%22E"
            "/@41.3,69.2,17z",
            (41.311111, 69.240556),
        ),
        (
            "https://consent.google.com/ml?continue="
            "https://www.google.com/maps/place/@41.311081,69.240562,17z&gl=UZ",
            TASHKENT,
        ),
    ],
)
def test_parse_url(url: str, expected: tuple[float, float]) -> None:
    point = google.parse_url(url)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx(expected, abs=1e-5)


def test_place_name_becomes_label() -> None:
    point = google.parse_url(
        "https://www.google.com/maps/place/Chorsu+Bazaar/@41.32,69.23,17z/data=!3d41.3263!4d69.2355"
    )
    assert point is not None
    assert point.label == "Chorsu Bazaar"


def test_center_is_not_label() -> None:
    point = google.parse_url("https://www.google.com/maps/place/@41.311081,69.240562,17z")
    assert point is not None
    assert point.label is None


@pytest.mark.parametrize(
    "url",
    [
        "https://www.google.com/maps/place/Chorsu+Bazaar",
        "https://www.google.com/maps?q=Tashkent",
        "https://consent.google.com/ml?continue=https://evil.com/@41.3,69.2",
        "https://www.google.com/maps/@0,0,3z",
    ],
)
def test_parse_url_without_point(url: str) -> None:
    assert google.parse_url(url) is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://maps.app.goo.gl/AbCdEf", True),
        ("https://goo.gl/maps/AbCdEf", True),
        ("https://goo.gl/AbCdEf", False),
        ("https://www.google.com/maps/@41.3,69.2,15z", True),
        ("https://maps.google.ru/?q=1,2", True),
        ("https://consent.google.com/ml?continue=x", True),
        ("https://www.google.com/search?q=maps", False),
        ("https://google.com.evil.com/maps/", False),
        ("https://yandex.ru/maps/", False),
    ],
)
def test_matches(url: str, expected: bool) -> None:
    assert google.matches(url) is expected


def test_parse_html_static_map() -> None:
    page = (
        '<meta property="og:title" content="Chorsu Bazaar - Google Maps">'
        '<meta content="https://maps.google.com/maps/api/staticmap?center=41.3%2C69.2'
        '&amp;zoom=15&amp;markers=41.3263%2C69.2355" property="og:image">'
    )
    point = google.parse_html(page)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))
    assert point.label == "Chorsu Bazaar"


def test_parse_html_app_state() -> None:
    page = "window.APP_INITIALIZATION_STATE=[[[4000.5,69.2355,41.3263],[0,0,0]"
    point = google.parse_html(page)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.3263, 69.2355))


def test_parse_html_without_coordinates() -> None:
    assert google.parse_html("<html>consent</html>") is None
