"""Учебные тесты шага 8.2; только вымышленные ОП."""

import pytest

from hr_pulse.analytics.actions import build_actions, rank_alerts, recommendation

R1 = ("КРАСНЫЙ", "ОП А", 4, 8.0, 4.0)
R2 = ("КРАСНЫЙ", "ОП Б", 9, 6.0, 3.0)
R3 = ("КРАСНЫЙ", "ОП В", 9, 7.0, 4.0)
Y = ("ЖЁЛТЫЙ", "ОП Г", 20, 5.0, 4.0)
G = ("ЗЕЛЁНЫЙ", "ОП Д", 2, 1.0, 2.0)
U = ("НЕТ ДАННЫХ", "ОП Е", 5, 3.0, None)


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([], []),
        ([G, U], []),
        ([R1], [R1]),
        ([Y, R1], [R1, Y]),
        ([R1, R2], [R2, R1]),
        ([R3, R2], [R2, R3]),
        ([Y, G, R3, U, R1, R2], [R2, R3, R1, Y]),
    ],
)
def test_rank_alerts(rows, expected):
    original = rows.copy()
    result = rank_alerts(rows)
    assert result == expected
    assert rows == original
    assert result is not rows


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("КРАСНЫЙ", "Проверить причины увольнений и динамику стажа."),
        ("ЖЁЛТЫЙ", "Сопоставить с прошлым месяцем; наблюдать динамику."),
        ("ЗЕЛЁНЫЙ", None),
        ("НЕТ ДАННЫХ", None),
        ("неизвестный", None),
    ],
)
def test_recommendation(level, expected):
    assert recommendation(level) == expected


def test_build_actions():
    lines = build_actions([Y, G, R1])
    assert lines == [
        "КРАСНЫЙ: ОП А — уволено 4; Кт 8,00 %, обычно 4,00 %. "
        "Проверить причины увольнений и динамику стажа.",
        "ЖЁЛТЫЙ: ОП Г — уволено 20; Кт 5,00 %, обычно 4,00 %. "
        "Сопоставить с прошлым месяцем; наблюдать динамику.",
    ]


def test_build_empty():
    assert build_actions([G, U]) == []


def test_build_zero_baseline():
    row = ("КРАСНЫЙ", "ОП А", 3, 5.0, 0.0)
    assert "обычно 0,00 %" in build_actions([row])[0]


def test_build_unknown_baseline():
    row = ("КРАСНЫЙ", "ОП А", 3, 5.0, None)
    assert "обычно нет данных" in build_actions([row])[0]
