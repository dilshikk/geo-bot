import pytest

from app.parsers.coords import parse_coords

TASHKENT = (41.311081, 69.240562)
TASHKENT_DMS = (41.311111, 69.240556)  # 41°18'40"N 69°14'26"E


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("41.311081, 69.240562", TASHKENT),
        ("41.311081 69.240562", TASHKENT),
        ("41.311081;69.240562", TASHKENT),
        ("41.311081/69.240562", TASHKENT),
        ("(41.311081, 69.240562)", TASHKENT),
        ("  41.311081,\u00a069.240562 ", TASHKENT),
        ("41,311081 69,240562", TASHKENT),
        ("41,311081; 69,240562", TASHKENT),
        ("lat: 41.311081, lon: 69.240562", TASHKENT),
        ("Lat=41.311081 Lng=69.240562", TASHKENT),
        ("широта 41,311081 долгота 69,240562", TASHKENT),
        ("-33.8688, 151.2093", (-33.8688, 151.2093)),
        ("−33.8688, 151.2093", (-33.8688, 151.2093)),  # типографский минус
        ("151.2093, -33.8688", (-33.8688, 151.2093)),  # явно перепутаны местами
        ("41°18'40\"N 69°14'26\"E", TASHKENT_DMS),
        ("69°14'26\"E, 41°18'40\"N", TASHKENT_DMS),
        ("41°18′40″ С 69°14′26″ В", TASHKENT_DMS),
        ("N41°18.667' E69°14.433'", (41.311117, 69.24055)),
        ("33°52'S 151°12'E", (-33.866667, 151.2)),
    ],
)
def test_parses(text: str, expected: tuple[float, float]) -> None:
    point = parse_coords(text)
    assert point is not None
    assert point.lat == pytest.approx(expected[0], abs=1e-5)
    assert point.lon == pytest.approx(expected[1], abs=1e-5)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Привет",
        "41, 69",  # целые числа — скорее всего не координаты
        "Амира Темура, 107",
        "Ташкент 41.31 69.24",  # лишний текст — не наш формат
        "0.0, 0.0",
        "91.5, 181.2",
        "41.31, 69.24, 12.5",
        "41.311081,69,240562",  # неоднозначная запятая
        "1.2.3, 4.5",
        "41°18'N 69°14'N",  # оба значения — широта
        "41°75'N 69°14'E",  # минут больше 59
    ],
)
def test_rejects(text: str) -> None:
    assert parse_coords(text) is None
