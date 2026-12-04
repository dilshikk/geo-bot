import pytest

from app.url_guard import UnsafeURLError, check_url


@pytest.mark.parametrize(
    "url",
    [
        "https://maps.apple.com/?ll=41.31,69.24",
        "https://maps.apple/p/AbCdEf",
        "https://waze.com/ul?ll=41.31,69.24",
        "https://www.waze.com/live-map",
        "https://www.openstreetmap.org/#map=17/41.31/69.24",
        "https://osm.org/go/abc",
    ],
)
def test_new_map_services_allowed(url: str) -> None:
    assert check_url(url).port == 443


@pytest.mark.parametrize(
    "url",
    [
        "https://apple.com/",
        "https://www.apple.com/maps/",
        "https://evilmaps.apple/",
        "https://maps.apple.com.evil.com/",
        "https://waze.com.evil.com/",
        "https://notwaze.com/",
        "https://openstreetmap.org.evil.com/",
    ],
)
def test_lookalike_hosts_blocked(url: str) -> None:
    with pytest.raises(UnsafeURLError):
        check_url(url)
