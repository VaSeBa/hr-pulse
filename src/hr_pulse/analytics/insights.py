"""Автовыводы за месяц: факты, а не предположения о причинах."""

import argparse
from pathlib import Path


def percent(value: float) -> str:
    """Число для текста отчёта: 4.5 → 4,50 %."""
    return f"{value:.2f}".replace(".", ",") + " %"


def turnover_sentence(current: float | None, previous: float | None) -> str:
    """Сравнить Кт двух одинаковых месяцев; пропуск не равен нулю."""
    if current is None or previous is None:
        return "Сравнение Кт год к году недоступно: нет данных."
    delta = round(current - previous, 2)
    prefix = f"Кт {percent(current)}: "
    amount = percent(abs(delta)).removesuffix(" %")
    if delta > 0:
        return prefix + f"вырос на {amount} п.п. год к году."
    if delta < 0:
        return prefix + f"снизился на {amount} п.п. год к году."
    return prefix + "без изменения год к году."


def risk_sentences(rows: list[tuple[str, str, int, float, float | None]]) -> list[str]:
    """Оставить красные и жёлтые сигналы в порядке исходного списка."""
    lines = []
    for level, department, dismissed, current, _usual in rows:
        if level not in ("КРАСНЫЙ", "ЖЁЛТЫЙ"):
            continue
        lines.append(f"{level}: {department} — Кт {percent(current)}, уволено {dismissed}.")
    return lines


def build_insights(
    current: float | None,
    previous: float | None,
    rows: list[tuple[str, str, int, float, float | None]],
) -> list[str]:
    """Собрать факты без доступа к базе и без вывода на экран."""
    lines = [turnover_sentence(current, previous)]
    alerts = risk_sentences(rows)
    lines.extend(alerts)
    if not rows:
        lines.append("Нет данных для светофора.")
    elif not alerts:
        lines.append("Красных и жёлтых сигналов по действующим правилам нет.")
    unknown = sum(level == "НЕТ ДАННЫХ" for level, *_ in rows)
    if unknown:
        lines.append(f"ОП без достаточной истории: {unknown}.")
    lines.append("Сверьте полноту причин увольнения и период выгрузки; выводы предварительные.")
    return lines


def collect(conn, month: str) -> list[str]:
    """Связать существующие расчёты с новым текстовым представлением."""
    from hr_pulse.analytics.dynamics import previous_year_month
    from hr_pulse.analytics.risk import assess
    from hr_pulse.db.ssch import turnover_for_month

    current = turnover_for_month(conn, month)
    previous = turnover_for_month(conn, previous_year_month(month))
    return build_insights(current.percent, previous.percent, assess(conn, month))


def main() -> None:
    from hr_pulse.db.ssch import month_label, parse_month
    from hr_pulse.db.storage import DEFAULT_DB, connect

    parser = argparse.ArgumentParser(description="Автовыводы по текучести за месяц")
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
    print(f"Автовыводы за {month_label(month)}:")
    for line in lines:
        print(f"  • {line}")


if __name__ == "__main__":
    main()
