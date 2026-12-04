from app.models import Point
from app.utils.formatters import (
    apple_maps_url,
    google_maps_url,
    twogis_url,
    waze_url,
    yandex_maps_url,
)
from app.utils.keyboards import point_keyboard

POINT = Point(lat=41.311081, lon=69.240562, label="Чорсу")


def test_keyboard_layout_and_urls() -> None:
    rows = point_keyboard(POINT).inline_keyboard
    assert [[b.text for b in row] for row in rows] == [
        ["Google Maps", "Яндекс Карты", "2ГИС"],
        ["Apple Maps", "Waze"],
    ]
    assert [[b.url for b in row] for row in rows] == [
        [google_maps_url(POINT), yandex_maps_url(POINT), twogis_url(POINT)],
        [apple_maps_url(POINT), waze_url(POINT)],
    ]


def test_all_buttons_are_https_links() -> None:
    for row in point_keyboard(POINT).inline_keyboard:
        for button in row:
            assert button.url is not None
            assert button.url.startswith("https://")
            assert button.callback_data is None
