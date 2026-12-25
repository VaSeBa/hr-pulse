import argparse
import sqlite3
from pathlib import Path

from hr_pulse.analytics.actions import RiskRow, build_actions
from hr_pulse.analytics.dynamics import data_months, previous_year_month
from hr_pulse.analytics.insights import percent, turnover_sentence
from hr_pulse.analytics.risk import NO_DATA, RED, YELLOW, assess
from hr_pulse.analytics.tenure import EARLY, count_buckets, dismissed_rows, early_share
from hr_pulse.db.ssch import month_label, parse_month, turnover_for_month
from hr_pulse.db.storage import DEFAULT_DB, connect
from hr_pulse.money.cost import cost_breakdown, rub, total
from hr_pulse.money.params import DEFAULTS, changed_keys, load_params

TOP = 5  # сколько ОП показываем в очереди проверки
REPORTS_DIR = Path("data") / "reports"

Section = tuple[str, list[str]]  # раздел записки: (заголовок, строки)

# Уволенные за месяц, у которых неизвестно, входит ли причина в текучесть
UNKNOWN_SQL = """
SELECT COUNT(*)
FROM episodes
WHERE counts_in_turnover IS NULL
  AND substr(fire_date, 1, 7) = :month
"""


def limit_lines(lines: list[str], limit: int = TOP) -> list[str]:
    """Первые limit строк; если что-то не поместилось — строка с остатком. (Задача 1.)"""
    shown = lines[:limit]
    hidden = len(lines) - len(shown)
    if hidden > 0:
        shown.append(f"Ещё ОП с сигналом: {hidden}.")
    return shown


def section_text(number: int, name: str, lines: list[str]) -> str:
    """Один раздел: заголовок с номером и строки под ним. (Пример к задаче 2.)"""
    return "\n".join([f"{number}. {name}", *[f"   • {line}" for line in lines]])


def render(title: str, sections: list[Section]) -> str:
    """Вся записка одним текстом; пустые разделы пропускаем. (Задача 2.)"""
    parts = [title]
    number = 1
    for name, lines in sections:
        if not lines:
            continue
        parts.append(section_text(number, name, lines))
        number = number + 1
    return "\n\n".join(parts)


def main_facts(
    dismissed: int, current: float | None, previous: float | None, rows: list[RiskRow]
) -> list[str]:
    """Раздел «Главное»: увольнения, Кт и число сигналов."""
    lines = [f"Уволено (входит в текучесть): {dismissed}."]
    if current is None:
        lines.append("Кт не посчитан: не введена ССЧ за этот месяц.")
    elif previous is None:
        lines.append(f"Кт {percent(current)}; за тот же месяц прошлого года ССЧ не введена.")
    else:
        lines.append(turnover_sentence(current, previous))
    levels = [row[0] for row in rows]
    lines.append(f"Сигналы светофора: красных {levels.count(RED)}, жёлтых {levels.count(YELLOW)}.")
    return lines


def early_facts(days: list[int]) -> list[str]:
    """Раздел «Кто уходит»: доля ушедших в первые 3 месяца. Увольнений нет — пустой список."""
    counts = count_buckets(days)
    share = early_share(counts)
    if share is None:
        return []
    early = sum(counts[label] for label in EARLY)
    return [f"В первые 3 месяца ушли {early} из {len(days)} ({percent(share)})."]


def cost_facts(dismissed: int, params: dict[str, float]) -> list[str]:
    """Раздел «Деньги»: оценка замены всех уволенных. Увольнений нет — пустой список."""
    if dismissed == 0:
        return []
    cost = rub(dismissed * total(cost_breakdown(params)))
    lines = [f"Замена уволенных ({dismissed}) — около {cost}."]
    if not changed_keys(params):
        lines.append("Расчёт по примерным суммам: свои параметры стоимости ещё не заданы.")
    return lines


def limitations(rows: list[RiskRow], unknown_reasons: int) -> list[str]:
    """Раздел «Ограничения»: чего записка не знает."""
    lines = []
    if unknown_reasons:
        lines.append(f"Увольнений без отметки «Входит / Не входит»: {unknown_reasons}.")
    no_history = sum(row[0] == NO_DATA for row in rows)
    if no_history:
        lines.append(f"ОП без достаточной истории: {no_history}.")
    lines.append("Записка показывает, где проверить, но не объясняет, почему люди уходят.")
    return lines


def build_memo(
    conn: sqlite3.Connection,
    month: str,
    top: int = TOP,
    params: dict[str, float] = DEFAULTS,
) -> str:
    """Взять готовые расчёты за месяц и собрать из них записку."""
    now = turnover_for_month(conn, month)
    before = turnover_for_month(conn, previous_year_month(month))
    rows = assess(conn, month)
    days = [days for _name, days in dismissed_rows(conn, month, month)]
    (unknown_reasons,) = conn.execute(UNKNOWN_SQL, {"month": month}).fetchone()
    sections = [
        ("Главное", main_facts(now.dismissed, now.percent, before.percent, rows)),
        ("Очередь проверки", limit_lines(build_actions(rows), top)),
        ("Кто уходит", early_facts(days)),
        ("Деньги", cost_facts(now.dismissed, params)),
        ("Ограничения", limitations(rows, unknown_reasons)),
    ]
    return render(f"Аналитическая записка: текучесть за {month_label(month)}", sections)


def save_memo(text: str, month: str, folder: Path = REPORTS_DIR) -> Path:
    """Записать записку в файл и вернуть его путь. Прежний файл за этот месяц заменяется."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"Записка_{month}.txt"
    path.write_text(text + "\n", encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Сводная аналитическая записка за месяц")
    parser.add_argument("month", nargs="?", help="месяц, мм.гггг (по умолчанию — последний в базе)")
    parser.add_argument("--top", type=int, default=TOP, help="сколько ОП в очереди (%(default)s)")
    parser.add_argument("--save", action="store_true", help=f"записать в папку {REPORTS_DIR}")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="файл базы (%(default)s)")
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top: нужно число от 1")
    if not args.db.is_file():
        parser.error("База не найдена. Сначала загрузите данные.")

    conn = connect(args.db)
    try:
        params, _unknown = load_params()
        bounds = data_months(conn)
        if bounds is None:
            parser.error("В базе нет данных.")
        first, last = bounds
        month = parse_month(args.month) if args.month else last
        if not first <= month <= last:
            parser.error(f"В базе данные за {month_label(first)}–{month_label(last)}.")
        text = build_memo(conn, month, args.top, params)
    except ValueError as error:
        parser.error(str(error))
    finally:
        conn.close()

    print(text)
    if args.save:
        print(f"\nСохранено: {save_memo(text, month)}")


if __name__ == "__main__":
    main()
