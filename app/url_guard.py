"""Защита от SSRF: проверка URL и IP-адресов до любого исходящего запроса.

Модуль не делает сетевых запросов и зависит только от стандартной библиотеки,
поэтому его легко покрыть тестами.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

# Бренды картографических сервисов: разрешаем «бренд.<известная зона>» и поддомены.
_BRANDS = frozenset({"yandex", "google", "2gis"})
_BRAND_SUFFIXES = frozenset(
    {
        "com", "ru", "uz", "kz", "by", "ua", "az", "kg", "tj", "am", "ge", "md",
        "ae", "de", "fr", "it", "es", "pl", "cz", "ee", "lv", "lt",
        "com.tr", "co.uk", "co.il", "com.ua", "com.cy",
    }
)
# Короткие ссылки и служебные домены — разрешены целиком, вместе с поддоменами.
# У Apple разрешены только карты (maps.apple.com, короткие maps.apple), а не apple.com.
_ALLOWED_DOMAINS = frozenset(
    {
        "ya.cc", "ya.ru", "goo.gl",
        "maps.apple.com", "maps.apple",
        "waze.com",
        "openstreetmap.org", "osm.org",
    }
)
_DEFAULT_PORTS = {"http": 80, "https": 443}


class UnsafeURLError(ValueError):
    """URL нельзя запрашивать: схема, хост, порт или учётные данные недопустимы."""


@dataclass(frozen=True, slots=True)
class Target:
    scheme: str
    host: str
    port: int


def check_url(url: str) -> Target:
    """Проверить URL до запроса. Возвращает хост и порт для проверки DNS."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("некорректный URL") from exc

    scheme = parts.scheme.lower()
    if scheme not in _DEFAULT_PORTS:
        raise UnsafeURLError(f"схема '{scheme}' запрещена")
    if parts.username is not None or parts.password is not None:
        raise UnsafeURLError("учётные данные в URL запрещены")

    host = (parts.hostname or "").rstrip(".")
    if not host:
        raise UnsafeURLError("в URL нет хоста")

    default_port = _DEFAULT_PORTS[scheme]
    if port is not None and port != default_port:
        raise UnsafeURLError(f"порт {port} запрещён")
    if not is_allowed_host(host):
        raise UnsafeURLError(f"хост '{host}' не входит в белый список")
    return Target(scheme=scheme, host=host, port=default_port)


def is_allowed_host(host: str) -> bool:
    """Хост из белого списка картографических сервисов. IP-адреса не допускаются."""
    host = host.lower().rstrip(".")
    if not host or _is_ip_literal(host):
        return False
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        return False

    labels = host.split(".")
    if any(not label for label in labels):
        return False
    for i, label in enumerate(labels):
        if ".".join(labels[i:]) in _ALLOWED_DOMAINS:
            return True
        if label in _BRANDS and ".".join(labels[i + 1 :]) in _BRAND_SUFFIXES:
            return True
    return False


def is_public_ip(raw: str) -> bool:
    """Публичный unicast-адрес. Приватные, loopback, link-local и т.п. — запрещены."""
    try:
        ip = ipaddress.ip_address(raw.split("%", 1)[0])
    except ValueError:
        return False
    # ::ffff:127.0.0.1 — это тот же loopback, проверяем вложенный IPv4.
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True
