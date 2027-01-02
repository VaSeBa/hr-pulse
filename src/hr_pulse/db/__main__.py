"""Загрузить выгрузки в базу: uv run python -m hr_pulse.db сотрудники.xlsx причины.xlsx
        [--fire-date "Адрес места проживания"] [--reference справочник.xlsx]
        [--db data/hr_pulse.db] [--on 30.09.2026] [--as-of 31.10.2026] [--force]
Журнал загрузок:  uv run python -m hr_pulse.db --history [--db data/hr_pulse.db]

Склеивает отчёты (шаги 3.2–3.4), загружает эпизоды в базу (новые — добавляет,
известные — обновляет), записывает загрузку в журнал и показывает численность.
Файл старше уже загруженных данных не грузит (если только не --force).
Печатает только числа и имена файлов.
"""

import argparse
from datetime import date
from pathlib import Path

from hr_pulse.core.formats_1c import parse_ru_date, ru_date
from hr_pulse.db.journal import (
    BackdatedLoadError,
    format_load,
    list_loads,
)
from hr_pulse.db.loader import LoadFiles, NoDatesError, load_files
from hr_pulse.db.storage import DEFAULT_DB, connect, headcount


def main() -> None:
    parser = argparse.ArgumentParser(description="Загрузить выгрузки в базу данных")
    parser.add_argument("employees", type=Path, nargs="?", help="выгрузка «Личные данные»")
    parser.add_argument("reasons", type=Path, nargs="?", help="выгрузка «Причины увольнений»")
    parser.add_argument("--fire-date", help="колонка с датой увольнения, если не узналась сама")
    parser.add_argument("--reference", type=Path, help="справочник причин «Входит / Не входит»")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="файл базы (%(default)s)")
    parser.add_argument("--on", help="дата для численности, дд.мм.гггг (по умолчанию сегодня)")
    parser.add_argument(
        "--as-of",
        help="на какую дату выгрузка, дд.мм.гггг (по умолчанию — "
        "последняя дата приёма или увольнения в файле)",
    )
    parser.add_argument("--force", action="store_true", help="грузить, даже если файл старше")
    parser.add_argument("--history", action="store_true", help="показать журнал загрузок")
    args = parser.parse_args()

    conn = connect(args.db)
    if args.history:
        loads = list_loads(conn)
        for load in loads:
            print(format_load(load))
        if not loads:
            print("Загрузок ещё не было")
        return
    if args.employees is None or args.reasons is None:
        parser.error("нужны два файла: сотрудники и причины (или ключ --history)")

    files = LoadFiles(
        employees=args.employees,
        reasons=args.reasons,
        reference=args.reference,
        fire_date=args.fire_date,
        as_of=parse_ru_date(args.as_of) if args.as_of else None,
        force=args.force,
    )
    try:
        report = load_files(conn, files)
    except BackdatedLoadError as error:
        print(f"Загрузка остановлена: {error}")
        print("Если вы уверены (например, исправленная выгрузка), добавьте --force")
        raise SystemExit(1) from error
    except NoDatesError as error:
        print("В файле нет ни одной даты — укажите дату выгрузки ключом --as-of")
        raise SystemExit(1) from error
    except ValueError as error:
        print(f"Не получилось подготовить данные: {error}")
        raise SystemExit(1) from error

    day = parse_ru_date(args.on) if args.on else date.today()
    print(f"Загрузка №{report.number}: данные на {ru_date(report.data_date)}")
    print(f"Новых эпизодов: {report.stats.new}")
    print(f"Изменилось: {report.stats.changed}")
    print(f"Без изменений: {report.stats.same}")
    print(f"Всего в базе: {report.total}")
    print(f"Списочная численность на {ru_date(day)}: {headcount(conn, day)}")
    conn.close()


if __name__ == "__main__":
    main()
