import pytest

from app.parsers.telegram import point_from_location


def test_plain_location() -> None:
    point = point_from_location(41.311081, 69.240562)
    assert point is not None
    assert (point.lat, point.lon) == pytest.approx((41.311081, 69.240562))
    assert point.label is None


def test_venue_title_becomes_label() -> None:
    point = point_from_location(41.3263, 69.2355, "  Чорсу   базар ")
    assert point is not None
    assert point.label == "Чорсу базар"


@pytest.mark.parametrize(("lat", "lon"), [(0.0, 0.0), (91.0, 10.0), (10.0, 181.0)])
def test_invalid_location(lat: float, lon: float) -> None:
    assert point_from_location(lat, lon) is None
