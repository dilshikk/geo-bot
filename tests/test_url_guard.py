import pytest

from app.url_guard import UnsafeURLError, check_url, is_allowed_host, is_public_ip


@pytest.mark.parametrize(
    "url",
    [
        "https://yandex.ru/maps/?pt=69.24,41.31",
        "https://yandex.uz/maps/10335/tashkent/",
        "https://YANDEX.COM./maps/",
        "http://yandex.com.tr/maps",
        "https://ya.cc/t/abc123",
        "https://www.google.com/maps/@41.31,69.24,17z",
        "https://www.google.co.uk/maps",
        "https://consent.google.com/ml?continue=x",
        "https://maps.app.goo.gl/AbCdEf",
        "https://goo.gl/maps/AbCdEf",
        "https://2gis.ru/tashkent",
        "https://go.2gis.com/abc",
    ],
)
def test_allowed_urls(url: str) -> None:
    target = check_url(url)
    assert target.port in (80, 443)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://yandex.ru/maps",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https:///maps",
        "http://localhost/",
        "http://127.0.0.1/",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[fe80::1]/",
        "https://evil.com/maps",
        "https://notgoogle.com/maps",
        "https://google.com.evil.com/maps",
        "https://yandex.ru.evil.com/",
        "https://goo.gl.evil.com/",
        "https://2gis.evil.ru/",
        "https://google.com@evil.com/",
        "https://user:pass@google.com/",
        "https://google.com:8080/",
        "https://google.com:99999/",
    ],
)
def test_blocked_urls(url: str) -> None:
    with pytest.raises(UnsafeURLError):
        check_url(url)


def test_ip_literal_is_never_allowed_host() -> None:
    assert not is_allowed_host("8.8.8.8")


@pytest.mark.parametrize("ip", ["8.8.8.8", "77.88.55.88", "2a00:1450:4001::200e"])
def test_public_ips(ip: str) -> None:
    assert is_public_ip(ip)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "0.0.0.0",
        "10.1.2.3",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "224.0.0.1",
        "::1",
        "fc00::1",
        "fe80::1%eth0",
        "::ffff:127.0.0.1",
        "not-an-ip",
    ],
)
def test_non_public_ips(ip: str) -> None:
    assert not is_public_ip(ip)
