"""Тесты шага 8.3: сводная записка. Все ОП и люди выдуманные."""

import pytest

from hr_pulse.analytics.memo import (
    build_memo,
    cost_facts,
    early_facts,
    limit_lines,
    limitations,
    main_facts,
    render,
    save_memo,
)
from hr_pulse.db.ssch import set_ssch
from hr_pulse.db.storage import connect
from hr_pulse.money.params import DEFAULTS

RED_ROW = ("КРАСНЫЙ", "ОП А", 4, 8.0, 4.0)
YELLOW_ROW = ("ЖЁЛТЫЙ", "ОП Б", 5, 5.0, 4.0)
NEW_ROW = ("НЕТ ДАННЫХ", "ОП В", 1, 3.0, None)


# ── Задача 1. limit_lines ──
@pytest.mark.parametrize(
    ("lines", "limit", "expected"),
    [
        ([], 2, []),
        (["А"], 2, ["А"]),
        (["А", "Б"], 2, ["А", "Б"]),
        (["А", "Б", "В"], 2, ["А", "Б", "Ещё ОП с сигналом: 1."]),
        (["А", "Б", "В", "Г"], 1, ["А", "Ещё ОП с сигналом: 3."]),
    ],
    ids=["empty", "shorter", "exact", "one-hidden", "three-hidden"],
)
def test_limit_lines(lines, limit, expected):
    assert limit_lines(lines, limit) == expected


def test_limit_lines_keeps_input():
    lines = ["А", "Б", "В"]
    limit_lines(lines, 2)
    assert lines == ["А", "Б", "В"]


# ── Задача 2. render ──
def test_render_one_section():
    assert render("Записка", [("Главное", ["факт"])]) == "Записка\n\n1. Главное\n   • факт"


def test_render_numbers():
    text = render("Записка", [("Главное", ["а"]), ("Очередь", ["б", "в"])])
    assert text == "Записка\n\n1. Главное\n   • а\n\n2. Очередь\n   • б\n   • в"


def test_render_skips_empty():
    text = render("Записка", [("Главное", ["а"]), ("Очередь", []), ("Итог", ["б"])])
    assert text == "Записка\n\n1. Главное\n   • а\n\n2. Итог\n   • б"


def test_render_title_only():
    assert render("Записка", [("Очередь", [])]) == "Записка"


# ── Готовые функции ──
def test_main_facts():
    assert main_facts(9, 6.5, 5.0, [RED_ROW, YELLOW_ROW, NEW_ROW]) == [
        "Уволено (входит в текучесть): 9.",
        "Кт 6,50 %: вырос на 1,50 п.п. год к году.",
        "Сигналы светофора: красных 1, жёлтых 1.",
    ]


def test_main_facts_without_ssch():
    assert "Кт не посчитан" in main_facts(9, None, 5.0, [])[1]
    assert main_facts(9, 6.5, None, [])[1].startswith("Кт 6,50 %;")


def test_early_facts():
    assert early_facts([10, 60, 400, 2000]) == ["В первые 3 месяца ушли 2 из 4 (50,00 %)."]
    assert early_facts([]) == []


def test_cost_facts_default_params():
    lines = cost_facts(2, DEFAULTS)  # одна замена — 168 000 ₽
    assert lines[0] == "Замена уволенных (2) — около 336 000 ₽."
    assert "примерным суммам" in lines[1]


def test_cost_facts_own_params():
    assert cost_facts(1, DEFAULTS | {"подбор": 25_000}) == [
        "Замена уволенных (1) — около 178 000 ₽."
    ]


def test_cost_facts_no_dismissals():
    assert cost_facts(0, DEFAULTS) == []


def test_limitations():
    assert len(limitations([RED_ROW], 0)) == 1
    assert limitations([NEW_ROW], 2)[:2] == [
        "Увольнений без отметки «Входит / Не входит»: 2.",
        "ОП без достаточной истории: 1.",
    ]


def test_save_memo(tmp_path):
    path = save_memo("текст", "2026-10", tmp_path / "reports")
    assert path.name == "Записка_2026-10.txt"
    assert path.read_text(encoding="utf-8") == "текст\n"


# ── Записка целиком, на маленькой базе ──
@pytest.fixture
def conn():
    """ОП А: 20 человек, трое уволены в октябре 2026, раньше не уходил никто."""
    connection = connect(":memory:")
    for i in range(20):
        fire, counts = ("2026-10-20", 1) if i < 3 else (None, None)
        connection.execute(
            "INSERT INTO episodes (tab_number, snils, top_department, hire_date, fire_date, "
            "counts_in_turnover) VALUES (?, ?, 'ОП А', '2024-01-10', ?, ?)",
            (f"T{i}", f"S{i}", fire, counts),
        )
    set_ssch(connection, "2026-10", 20)
    yield connection
    connection.close()


def test_build_memo(conn):
    text = build_memo(conn, "2026-10")
    assert text.startswith("Аналитическая записка: текучесть за 10.2026\n\n1. Главное")
    assert "красных 1, жёлтых 0" in text
    assert "4. Деньги" in text
    assert text.count("ОП А") == 1  # ОП назван один раз


def test_build_memo_quiet_month(conn):
    text = build_memo(conn, "2026-09")
    assert "Очередь проверки" not in text
    assert "2. Ограничения" in text
