from urllib.parse import parse_qs, urlsplit

from app.models import Point
from app.utils.formatters import (
    apple_maps_url,
    format_point_summary,
    google_maps_url,
    twogis_url,
    waze_url,
    yandex_maps_url,
)

POINT = Point(lat=41.311081, lon=69.240562)


def test_google_url_is_lat_lon() -> None:
    assert "query=41.311081%2C69.240562" in google_maps_url(POINT)


def test_yandex_url_is_lon_lat() -> None:
    assert "pt=69.240562%2C41.311081" in yandex_maps_url(POINT)


def test_twogis_url_is_lon_lat() -> None:
    assert twogis_url(POINT) == "https://2gis.ru/geo/69.240562,41.311081"


def test_apple_url_is_lat_lon_with_label() -> None:
    url = apple_maps_url(Point(lat=41.311081, lon=69.240562, label="Чорсу & базар"))
    params = parse_qs(urlsplit(url).query)
    assert urlsplit(url).hostname == "maps.apple.com"
    assert params["ll"] == ["41.311081,69.240562"]
    assert params["q"] == ["Чорсу & базар"]


def test_apple_url_without_label() -> None:
    assert "q" not in parse_qs(urlsplit(apple_maps_url(POINT)).query)


def test_waze_url_is_lat_lon() -> None:
    params = parse_qs(urlsplit(waze_url(POINT)).query)
    assert params["ll"] == ["41.311081,69.240562"]
    assert params["navigate"] == ["yes"]


def test_summary_contains_copyable_coords() -> None:
    assert "<code>41.311081, 69.240562</code>" in format_point_summary(POINT)


def test_summary_has_no_links() -> None:
    # Ссылки на карты теперь кнопками, в тексте их быть не должно.
    assert "<a " not in format_point_summary(POINT)


def test_summary_escapes_label() -> None:
    summary = format_point_summary(Point(lat=1.5, lon=2.5, label="<b>x</b> & y"))
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y" in summary
