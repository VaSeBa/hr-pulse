"""Загрузка выгрузок в базу: одна функция и для окна, и для команды hr_pulse.db."""

import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from hr_pulse.core.fields import Field
from hr_pulse.db.journal import check_not_backdated, latest_event, record_load
from hr_pulse.db.storage import LoadStats, count_episodes, upsert_episodes
from hr_pulse.ingest.mapping import apply_mapping, map_columns
from hr_pulse.ingest.merge import load_mapped, merge_reasons
from hr_pulse.ingest.reader import read_1c_table
from hr_pulse.ingest.reasons import apply_reference, load_reference
from hr_pulse.ingest.rehires import mark_rehires


@dataclass(frozen=True)
class LoadFiles:
    """Что загружаем и с какими настройками."""

    employees: Path
    reasons: Path
    reference: Path | None = None  # справочник «Входит / Не входит»
    fire_date: str | None = None  # колонка с датой увольнения, если не узналась сама
    as_of: date | None = None  # на какую дату выгрузка; None — последняя дата в файле
    force: bool = False  # грузить, даже если файл старше базы


@dataclass(frozen=True)
class LoadReport:
    """Итог загрузки: только числа и названия причин."""

    number: int  # номер в журнале
    data_date: date
    stats: LoadStats
    total: int  # эпизодов в базе после загрузки
    unknown: dict[str, int] = field(default_factory=dict)  # причин нет в справочнике


class FireDateNotFoundError(ValueError):
    """Не узнали колонку с датой увольнения. candidates — колонки, похожие на даты."""

    def __init__(self, candidates: list[str]) -> None:
        super().__init__("в отчёте «Сотрудники» не найдено: Дата увольнения")
        self.candidates = candidates


class NoDatesError(ValueError):
    """В файле нет ни одной даты: непонятно, на какой день выгрузка."""


def read_employees(path: Path, fire_date: str | None = None) -> pd.DataFrame:
    """Прочитать сотрудников; не нашли дату увольнения — подсказать похожие колонки."""
    frame = read_1c_table(path).frame
    if fire_date and fire_date not in [str(name) for name in frame.columns]:
        raise ValueError(f"в отчёте «Сотрудники» нет колонки «{fire_date}»")
    mapping = map_columns(frame, {fire_date: Field.FIRE_DATE} if fire_date else None)
    if Field.FIRE_DATE not in mapping.fields.values():
        raise FireDateNotFoundError(mapping.suggestions.get(Field.FIRE_DATE, []))
    return apply_mapping(frame, mapping)


def load_files(conn: sqlite3.Connection, files: LoadFiles) -> LoadReport:
    """Прочитать файлы, соединить, записать в базу и в журнал. Файл старше базы — ошибка."""
    employees = read_employees(files.employees, files.fire_date)
    frame = merge_reasons(employees, load_mapped(files.reasons)).frame
    unknown: dict[str, int] = {}
    if files.reference:
        marked = apply_reference(frame, load_reference(files.reference))
        frame, unknown = marked.frame, marked.unknown
    frame = mark_rehires(frame).frame

    data_date = files.as_of or latest_event(frame)
    if data_date is None:
        raise NoDatesError("в файле нет ни одной даты приёма или увольнения")
    if not files.force:
        check_not_backdated(conn, data_date)

    stats = upsert_episodes(conn, frame)
    number = record_load(conn, files.employees.name, data_date, stats)
    return LoadReport(number, data_date, stats, count_episodes(conn), unknown)
