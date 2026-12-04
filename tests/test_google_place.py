import pytest

from app.parsers import google


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.google.com/maps/place/Chorsu+Bazaar", "Chorsu Bazaar"),
        ("https://www.google.com/maps/place/Chorsu+Bazaar/@41.32,69.23,17z", "Chorsu Bazaar"),
        ("https://www.google.com/maps?q=Tashkent", "Tashkent"),
        ("https://maps.google.com/?q=%D0%A7%D0%BE%D1%80%D1%81%D1%83", "Чорсу"),
        ("https://www.google.com/maps/search/?api=1&query=Amir+Temur+Square", "Amir Temur Square"),
        ("https://www.google.com/maps/search/Magic+City", "Magic City"),
        ("https://www.google.com/maps/dir/?api=1&destination=Tashkent+City", "Tashkent City"),
        (
            "https://consent.google.com/ml?continue="
            "https://www.google.com/maps/place/Chorsu+Bazaar&gl=UZ",
            "Chorsu Bazaar",
        ),
    ],
)
def test_place_query(url: str, expected: str) -> None:
    assert google.place_query(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://www.google.com/maps/@41.311081,69.240562,15z",
        "https://www.google.com/maps/place/@41.311081,69.240562,17z",
        "https://maps.google.com/?q=41.311081,69.240562",
        "https://www.google.com/maps?q=loc:41.31,69.24",
        "https://www.google.com/maps?q=12345",
        "https://maps.app.goo.gl/AbCdEf",
        "https://consent.google.com/ml?continue=https://evil.com/maps/place/X",
    ],
)
def test_place_query_without_name(url: str) -> None:
    assert google.place_query(url) is None
