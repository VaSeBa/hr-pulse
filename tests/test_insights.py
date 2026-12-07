"""Практика шага 8.1: текстовые выводы без настоящих данных."""

import pytest

from hr_pulse.analytics.insights import build_insights, percent, risk_sentences, turnover_sentence


@pytest.mark.parametrize(
    ("current", "previous", "expected"),
    [
        (5.0, 4.0, "Кт 5,00 %: вырос на 1,00 п.п. год к году."),
        (3.0, 4.0, "Кт 3,00 %: снизился на 1,00 п.п. год к году."),
        (4.0, 4.0, "Кт 4,00 %: без изменения год к году."),
        (0.0, 2.0, "Кт 0,00 %: снизился на 2,00 п.п. год к году."),
        (2.0, 0.0, "Кт 2,00 %: вырос на 2,00 п.п. год к году."),
        (4.004, 4.0, "Кт 4,00 %: без изменения год к году."),
        (None, 4.0, "Сравнение Кт год к году недоступно: нет данных."),
        (4.0, None, "Сравнение Кт год к году недоступно: нет данных."),
        (None, None, "Сравнение Кт год к году недоступно: нет данных."),
    ],
)
def test_turnover_sentence(current, previous, expected):
    assert turnover_sentence(current, previous) == expected


RED = ("КРАСНЫЙ", "ОП Северное", 5, 8.0, 4.0)
YELLOW = ("ЖЁЛТЫЙ", "ОП Восточное", 4, 5.0, 4.0)
GREEN = ("ЗЕЛЁНЫЙ", "ОП Центральное", 1, 2.0, 4.0)
UNKNOWN = ("НЕТ ДАННЫХ", "ОП Новое", 2, 3.0, None)
RED_TEXT = "КРАСНЫЙ: ОП Северное — Кт 8,00 %, уволено 5."
YELLOW_TEXT = "ЖЁЛТЫЙ: ОП Восточное — Кт 5,00 %, уволено 4."


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([], []),
        ([GREEN, UNKNOWN], []),
        ([RED], [RED_TEXT]),
        ([YELLOW], [YELLOW_TEXT]),
        ([RED, GREEN, YELLOW, UNKNOWN], [RED_TEXT, YELLOW_TEXT]),
        ([YELLOW, RED], [YELLOW_TEXT, RED_TEXT]),
    ],
)
def test_risk_sentences(rows, expected):
    assert risk_sentences(rows) == expected


def test_percent():
    assert percent(4.5) == "4,50 %"


def test_build_empty():
    lines = build_insights(None, None, [])
    assert "Нет данных для светофора." in lines
    assert "Красных и жёлтых сигналов" not in " ".join(lines)


def test_build_unknown():
    lines = build_insights(4.0, 4.0, [UNKNOWN])
    assert "ОП без достаточной истории: 1." in lines
    assert any("предварительные" in line for line in lines)


def test_build_alert():
    lines = build_insights(5.0, 4.0, [RED, GREEN])
    assert lines[1] == RED_TEXT
    assert len(lines) == 3
