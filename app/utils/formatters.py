"""Тексты ответов и форматирование сообщений (HTML parse mode)."""

from __future__ import annotations

from html import escape
from urllib.parse import urlencode

from app.models import Point

SUPPORTED_SERVICES = "Яндекс Карты, Google Maps, 2ГИС, Apple Maps, Waze и OpenStreetMap"

EXAMPLES = (
    "• <code>41.311081, 69.240562</code>\n"
    f"• ссылка на {SUPPORTED_SERVICES}\n"
    "• адрес: <code>Ташкент, проспект Амира Темура, 107Б</code>\n"
    "• геопозиция из Telegram (скрепка → Геопозиция)"
)

START_TEXT = (
    "Привет! Я превращаю ссылки на карты, координаты и адреса "
    "в точку геолокации Telegram.\n\n"
    f"Пришлите, например:\n{EXAMPLES}"
)

HELP_TEXT = (
    "<b>Что я понимаю</b>\n"
    f"{EXAMPLES}\n\n"
    "В ответ пришлю точку на карте, которую можно переслать "
    "или открыть в навигаторе кнопками под ней. На присланную геопозицию отвечу "
    "координатами и кнопками карт."
)

NOT_SUPPORTED_TEXT = (
    "Я принимаю только ссылки на карты, координаты, адрес или геопозицию.\n\n"
    f"Примеры:\n{EXAMPLES}"
)

NOT_FOUND_TEXT = (
    "Не удалось распознать координаты.\n\n"
    f"Примеры:\n{EXAMPLES}"
)

UNSUPPORTED_LINK_TEXT = (
    f"Эту ссылку я не понимаю. Поддерживаются {SUPPORTED_SERVICES} — "
    "или пришлите координаты."
)

LINK_FETCH_FAILED_TEXT = (
    "Не получилось открыть ссылку: сервис карт не ответил вовремя. "
    "Попробуйте ещё раз или пришлите координаты."
)

GEOCODE_FAILED_TEXT = (
    "Не получилось найти адрес: сервис поиска сейчас не отвечает. "
    "Попробуйте через минуту или пришлите ссылку на карту."
)

INVALID_LOCATION_TEXT = "Не получилось прочитать эту геопозицию. Пришлите её ещё раз."

RATE_LIMITED_TEXT = "Слишком много запросов, подождите минуту."


def too_long_text(limit: int) -> str:
    return f"Сообщение слишком длинное. Пришлите не больше {limit} символов."


def format_coords(point: Point) -> str:
    # 6 знаков после точки — точность ~10 см, больше не нужно.
    return f"{point.lat:.6f}, {point.lon:.6f}"


def _lat_lon(point: Point) -> str:
    return f"{point.lat:.6f},{point.lon:.6f}"


def google_maps_url(point: Point) -> str:
    query = urlencode({"api": 1, "query": _lat_lon(point)})
    return f"https://www.google.com/maps/search/?{query}"


def yandex_maps_url(point: Point) -> str:
    # У Яндекса порядок «долгота,широта».
    query = urlencode({"pt": f"{point.lon:.6f},{point.lat:.6f}", "z": 17, "l": "map"})
    return f"https://yandex.ru/maps/?{query}"


def twogis_url(point: Point) -> str:
    # У 2ГИС тоже «долгота,широта»; /geo/ ставит метку в точку.
    return f"https://2gis.ru/geo/{point.lon:.6f},{point.lat:.6f}"


def apple_maps_url(point: Point) -> str:
    params = {"ll": _lat_lon(point)}
    if point.label:
        params["q"] = point.label
    return f"https://maps.apple.com/?{urlencode(params)}"


def waze_url(point: Point) -> str:
    # navigate=yes сразу предлагает построить маршрут.
    return f"https://waze.com/ul?{urlencode({'ll': _lat_lon(point), 'navigate': 'yes'})}"


def format_point_summary(point: Point) -> str:
    """Название и координаты для копирования. Ссылки на карты — кнопками под сообщением."""
    lines: list[str] = []
    if point.label:
        lines.append(f"<b>{escape(point.label)}</b>")
    lines.append(f"<code>{format_coords(point)}</code>")
    return "\n".join(lines)
