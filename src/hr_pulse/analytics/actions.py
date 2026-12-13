"""Очередность проверки сигналов и рекомендации без выдуманных причин."""

import argparse
from pathlib import Path

from hr_pulse.analytics.insights import build_insights, percent

RiskRow = tuple[str, str, int, float, float | None]

PRIORITY = {"КРАСНЫЙ": 0, "ЖЁЛТЫЙ": 1}


def rank_alerts(rows: list[RiskRow]) -> list[RiskRow]:
    """Оставить сигналы и отсортировать: цвет, число увольнений, название."""
    alerts = [row for row in rows if row[0] in PRIORITY]
    return sorted(
        alerts,
        key=lambda row: (PRIORITY[row[0]], -row[2], row[1]),
    )


def recommendation(level: str) -> str | None:
    """Вернуть действие для красного или жёлтого сигнала; иначе None."""
    if level == "КРАСНЫЙ":
        return "Проверить причины увольнений и динамику стажа."
    if level == "ЖЁЛТЫЙ":
        return "Сопоставить с прошлым месяцем; наблюдать динамику."
    return None


def build_actions(rows: list[RiskRow]) -> list[str]:
    """Сформировать очередь действий с обоснованием по исходным цифрам."""
    lines = []
    for level, department, dismissed, current, usual in rank_alerts(rows):
        action = recommendation(level)
        if action is None:
            continue
        baseline = "нет данных" if usual is None else percent(usual)
        lines.append(
            f"{level}: {department} — уволено {dismissed}; "
            f"Кт {percent(current)}, обычно {baseline}. {action}"
        )
    return lines


def collect(conn, month: str) -> list[str]:
    """Использовать существующие расчёты, затем добавить очередь действий."""
    from hr_pulse.analytics.dynamics import previous_year_month
    from hr_pulse.analytics.risk import assess
    from hr_pulse.db.ssch import turnover_for_month

    current = turnover_for_month(conn, month)
    previous = turnover_for_month(conn, previous_year_month(month))
    rows = assess(conn, month)
    lines = build_insights(current.percent, previous.percent, rows)
    actions = build_actions(rows)
    if actions:
        lines.extend(["Очередность проверки:", *actions])
    return lines


def main() -> None:
    from hr_pulse.db.ssch import month_label, parse_month
    from hr_pulse.db.storage import DEFAULT_DB, connect

    parser = argparse.ArgumentParser(description="Приоритеты автовыводов")
    parser.add_argument("month", help="месяц, мм.гггг")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    try:
        month = parse_month(args.month)
        if not args.db.is_file():
            raise ValueError("База не найдена. Сначала загрузите данные.")
        conn = connect(args.db)
        try:
            lines = collect(conn, month)
        finally:
            conn.close()
    except ValueError as error:
        parser.error(str(error))
    print(f"Приоритеты за {month_label(month)}:")
    for line in lines:
        print(line)


if __name__ == "__main__":
    main()
