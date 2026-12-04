"""Распознавание координат, присланных текстом.

Поддерживается:
- десятичные: ``41.311081, 69.240562``, ``41.311081 69.240562``,
  ``41.311081;69.240562``, ``41.311081/69.240562``;
- десятичная запятая, если пара разделена пробелом или ``;``:
  ``41,311081 69,240562``;
- с подписями: ``lat: 41.31, lon: 69.24``, ``широта 41.31 долгота 69.24``;
- градусы-минуты-секунды: ``41°18'40"N 69°14'26"E``, ``41°18.67′ С 69°14.43′ В``.

Сообщение должно целиком состоять из координат: числа внутри адреса
(«Амира Темура, 107») не должны превращаться в точку.
Порядок всегда ``широта, долгота``; если первое число по модулю больше 90,
а второе нет — значения явно перепутаны, и мы меняем их местами.
"""

from __future__ import annotations

import re

from app.models import Point, is_valid

_NUM = r"[-+−]?\d{1,3}(?:\.\d+)"
_NUM_COMMA = r"[-+−]?\d{1,3}(?:[.,]\d+)"

# Десятичная точка: любые разделители из ТЗ.
_DECIMAL_RE = re.compile(rf"^\(?\s*({_NUM})\s*(?:[,;/]\s*|\s+)({_NUM})\s*\)?$")
# Десятичная запятая: только пробел или «;» между числами, иначе неоднозначно.
_DECIMAL_COMMA_RE = re.compile(rf"^({_NUM_COMMA})\s*(?:;\s*|\s+)({_NUM_COMMA})$")

_LAT_LABEL = r"(?:lat(?:itude)?|широта|ш)"
_LON_LABEL = r"(?:lon(?:gitude)?|lng|долгота|д)"
_LABELED_RE = re.compile(
    rf"^{_LAT_LABEL}\.?\s*[:=]?\s*({_NUM_COMMA})\s*[,;]?\s*"
    rf"{_LON_LABEL}\.?\s*[:=]?\s*({_NUM_COMMA})$",
    re.IGNORECASE,
)

_HEMI = r"[NSEWСЮВЗnsewсювз]"
_DMS_BODY = (
    r"(\d{1,3}(?:[.,]\d+)?)\s*[°º]\s*"
    r"(?:(\d{1,2}(?:[.,]\d+)?)\s*['′’]\s*)?"
    r"(?:(\d{1,2}(?:[.,]\d+)?)\s*(?:\"|″|''|”))?"
)
# Полушарие после числа (41°18'40"N) или без него; и вариант «N41°18'40"».
_DMS_SUFFIX = rf"{_DMS_BODY}\s*({_HEMI})?"
_DMS_PREFIX = rf"({_HEMI})\s*{_DMS_BODY}"
_DMS_SUFFIX_RE = re.compile(rf"^{_DMS_SUFFIX}\s*[,;/]?\s*{_DMS_SUFFIX}$")
_DMS_PREFIX_RE = re.compile(rf"^{_DMS_PREFIX}\s*[,;/]?\s*{_DMS_PREFIX}$")

_NEGATIVE_HEMI = frozenset("SWЮЗ")
_LAT_HEMI = frozenset("NSСЮ")
_LON_HEMI = frozenset("EWВЗ")


def parse_coords(text: str) -> Point | None:
    """Вернуть точку, если весь текст — это пара координат, иначе ``None``."""
    cleaned = _normalize(text)
    if not cleaned:
        return None

    for pattern in (_DECIMAL_RE, _DECIMAL_COMMA_RE, _LABELED_RE):
        match = pattern.match(cleaned)
        if match:
            return _build(_to_float(match.group(1)), _to_float(match.group(2)))

    match = _DMS_SUFFIX_RE.match(cleaned)
    if match:
        g = match.groups()
        return _parse_dms([(g[0], g[1], g[2], g[3]), (g[4], g[5], g[6], g[7])])
    match = _DMS_PREFIX_RE.match(cleaned)
    if match:
        g = match.groups()
        return _parse_dms([(g[1], g[2], g[3], g[0]), (g[5], g[6], g[7], g[4])])
    return None


def _normalize(text: str) -> str:
    # Неразрывные пробелы и пробелы по краям часто приходят при копировании.
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def _to_float(raw: str) -> float:
    return float(raw.replace("−", "-").replace(",", "."))


def _build(lat: float, lon: float) -> Point | None:
    if abs(lat) > 90 and abs(lon) <= 90:
        lat, lon = lon, lat
    if not is_valid(lat, lon):
        return None
    return Point(lat=lat, lon=lon)


def _dms_to_decimal(deg: str, minutes: str | None, seconds: str | None) -> float:
    value = _to_float(deg)
    if minutes:
        value += _to_float(minutes) / 60
    if seconds:
        value += _to_float(seconds) / 3600
    return value


_DmsPart = tuple[str, str | None, str | None, str | None]


def _parse_dms(parts: list[_DmsPart]) -> Point | None:
    """parts: [(градусы, минуты, секунды, полушарие), ...] для двух чисел."""
    parsed: list[tuple[float, str | None]] = []
    for deg, minutes, seconds, hemi_raw in parts:
        if (minutes and _to_float(minutes) >= 60) or (seconds and _to_float(seconds) >= 60):
            return None
        hemi = hemi_raw.upper() if hemi_raw else None
        value = _dms_to_decimal(deg, minutes, seconds)
        if hemi in _NEGATIVE_HEMI:
            value = -value
        parsed.append((value, hemi))

    (a, hemi_a), (b, hemi_b) = parsed
    # Если полушария указаны в порядке «долгота, широта» — переставляем.
    if hemi_a in _LON_HEMI and hemi_b in _LAT_HEMI:
        a, b = b, a
    elif (hemi_a in _LAT_HEMI and hemi_b in _LAT_HEMI) or (
        hemi_a in _LON_HEMI and hemi_b in _LON_HEMI
    ):
        return None
    return _build(a, b)
