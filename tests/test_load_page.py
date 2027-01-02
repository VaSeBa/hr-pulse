"""Тесты страницы «Загрузка» и функции load_files. Данные выдуманные."""

import threading

import pytest
from PySide6.QtWidgets import QFileDialog

from hr_pulse.db import loader
from hr_pulse.db.journal import BackdatedLoadError, list_loads
from hr_pulse.db.loader import FireDateNotFoundError, LoadFiles, load_files
from hr_pulse.db.storage import connect, count_episodes
from hr_pulse.demo.export_1c import (
    write_employees_report,
    write_reasons_reference,
    write_reasons_report,
)
from hr_pulse.demo.generator import FakeCompany, GeneratorConfig
from hr_pulse.demo.monthly import october_rows
from hr_pulse.ui import load_page
from hr_pulse.ui.load_page import LOAD, LOAD_ANYWAY, FilePicker, LoadPage, LoadWorker
from hr_pulse.ui.main_window import MainWindow

WAIT = 10_000  # сколько миллисекунд ждать поток


@pytest.fixture(scope="module")
def exports(tmp_path_factory):
    """Папка с выгрузками: сентябрь, октябрь и файл без колонки «Дата увольнения»."""
    folder = tmp_path_factory.mktemp("выгрузки")
    rows = FakeCompany(GeneratorConfig()).generate()
    october = october_rows(rows)
    write_employees_report(rows, folder / "сентябрь.xlsx")
    write_employees_report(october, folder / "октябрь.xlsx")
    write_employees_report(rows, folder / "другое_название.xlsx", mislabel_fire_date=True)
    write_reasons_report(rows, folder / "причины.xlsx", period="01.01.2024 - 30.09.2026")
    write_reasons_report(october, folder / "причины_10.xlsx", period="01.01.2024 - 31.10.2026")
    write_reasons_reference(folder / "справочник.xlsx")
    return folder


@pytest.fixture
def conn(tmp_path):
    connection = connect(tmp_path / "база.db")
    yield connection
    connection.close()


@pytest.fixture
def page(qapp, tmp_path):
    widget = LoadPage(tmp_path / "окно.db")
    yield widget
    widget.wait()


def dialog_returns(monkeypatch, name):
    """Вместо настоящего окна выбора — готовый ответ."""
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (name, "Excel (*.xlsx)"))


def pick(page, employees, reasons, reference=None):
    for picker, path in (
        (page.employees, employees),
        (page.reasons, reasons),
        (page.reference, reference),
    ):
        picker.path = path
        picker.changed.emit()


def run_load(page, qapp):
    """Нажать «Загрузить» и дождаться ответа."""
    page.start()
    assert page.worker.wait(WAIT)
    qapp.processEvents()  # доставить сигнал из потока


# --- Задача 1 ---
def test_choose_remembers_file(qapp, monkeypatch):
    picker = FilePicker("Сотрудники")
    dialog_returns(monkeypatch, "/папка/октябрь.xlsx")
    picker.choose()
    assert picker.path is not None
    assert picker.path.name == "октябрь.xlsx"
    assert picker.label.text() == "октябрь.xlsx"


def test_choose_cancel_changes_nothing(qapp, monkeypatch):
    picker = FilePicker("Сотрудники")
    dialog_returns(monkeypatch, "/папка/октябрь.xlsx")
    picker.choose()
    dialog_returns(monkeypatch, "")  # открыли ещё раз и нажали «Отмена»
    picker.choose()
    assert picker.path is not None
    assert picker.path.name == "октябрь.xlsx"
    assert picker.label.text() == "октябрь.xlsx"


def test_choose_two_files_enable_button(page, monkeypatch):
    dialog_returns(monkeypatch, "/папка/файл.xlsx")
    assert not page.button.isEnabled()
    page.employees.choose()
    assert not page.button.isEnabled()
    page.reasons.choose()
    assert page.button.isEnabled()


# --- Задача 2 ---
def test_worker_sends_report(qapp, exports, tmp_path):
    files = LoadFiles(exports / "сентябрь.xlsx", exports / "причины.xlsx")
    worker = LoadWorker(tmp_path / "поток.db", files)
    got = []
    worker.done.connect(got.append)
    worker.run()
    assert len(got) == 1
    assert got[0].number == 1


def test_worker_shows_result_on_page(page, qapp, exports):
    pick(page, exports / "сентябрь.xlsx", exports / "причины.xlsx", exports / "справочник.xlsx")
    signals = []
    page.loaded.connect(lambda: signals.append("loaded"))
    run_load(page, qapp)
    assert "Готово. Загрузка №1: данные на 30.09.2026." in page.text.toPlainText()
    assert signals == ["loaded"]
    assert page.button.isEnabled()
    assert page.progress.isHidden()


def test_worker_does_not_freeze_window(page, qapp, exports, monkeypatch):
    """Пока поток занят, start() уже вернул управление окну."""
    go_on = threading.Event()
    threads = []

    def slow_load(conn, files):
        threads.append(threading.current_thread())
        go_on.wait(2)
        raise ValueError("проверка")

    monkeypatch.setattr(load_page, "load_files", slow_load)
    pick(page, exports / "сентябрь.xlsx", exports / "причины.xlsx")
    page.start()
    busy = page.worker.isRunning()
    button_enabled = page.button.isEnabled()
    go_on.set()
    assert page.worker.wait(WAIT)
    assert threads != [threading.main_thread()], "загрузка идёт в потоке окна: оно зависнет"
    assert busy, "поток не запущен"
    assert not button_enabled  # второй раз нажать нельзя


# --- Готовый код: страница ---
def test_page_without_db(page):
    assert page.text.toPlainText() == "Загрузок ещё не было."
    assert not page.db_path.exists()  # просмотр не создаёт базу
    assert page.button.text() == LOAD


def test_page_explains_wrong_file(page, qapp, exports, tmp_path):
    wrong = tmp_path / "не_excel.xlsx"
    wrong.write_text("это не Excel", encoding="utf-8")
    pick(page, wrong, exports / "причины.xlsx")
    page.start()
    page.wait()
    qapp.processEvents()
    assert page.text.toPlainText().startswith("Не получилось загрузить")
    assert page.button.isEnabled()  # можно выбрать другой файл


def test_page_suggests_fire_date_column(page, qapp, exports):
    pick(page, exports / "другое_название.xlsx", exports / "причины.xlsx")
    page.start()
    page.wait()
    qapp.processEvents()
    assert page.fire_date.text() == "Адрес места проживания"
    assert "Откройте файл и проверьте" in page.text.toPlainText()


def test_page_asks_before_old_file(page):
    pick(page, "a.xlsx", "b.xlsx")
    page.show_error(BackdatedLoadError("файл старше базы"))
    assert page.force
    assert page.button.text() == LOAD_ANYWAY
    page.reasons.changed.emit()  # выбрали другой файл — разрешение снято
    assert not page.force
    assert page.button.text() == LOAD


def test_page_other_error_keeps_normal_button(page):
    page.show_error(BackdatedLoadError("файл старше базы"))
    page.show_error(ValueError("файл пропал"))
    assert not page.force
    assert page.button.text() == LOAD


def test_window_refreshes_home_after_load(qapp, exports, tmp_path):
    window = MainWindow(tmp_path / "база.db", tmp_path / "ui.json")
    files = LoadFiles(
        exports / "октябрь.xlsx", exports / "причины_10.xlsx", exports / "справочник.xlsx"
    )
    before = window.home.text.toPlainText()
    connection = connect(window.load_page.db_path)
    report = load_files(connection, files)
    connection.close()
    window.load_page.show_report(report)
    assert window.home.text.toPlainText() != before


# --- Готовый код: load_files ---
def test_load_files_writes_db_and_journal(conn, exports):
    files = LoadFiles(
        exports / "сентябрь.xlsx", exports / "причины.xlsx", exports / "справочник.xlsx"
    )
    report = load_files(conn, files)
    assert report.stats.new == report.total == count_episodes(conn)
    assert [load.source for load in list_loads(conn)] == ["сентябрь.xlsx"]
    again = load_files(conn, files)
    assert (again.number, again.stats.new, again.stats.changed) == (2, 0, 0)


def test_load_files_stops_on_old_file(conn, exports):
    load_files(conn, LoadFiles(exports / "октябрь.xlsx", exports / "причины_10.xlsx"))
    old = LoadFiles(exports / "сентябрь.xlsx", exports / "причины.xlsx")
    with pytest.raises(BackdatedLoadError):
        load_files(conn, old)
    assert len(list_loads(conn)) == 1  # база не тронута
    forced = LoadFiles(old.employees, old.reasons, force=True)
    assert load_files(conn, forced).number == 2


def test_load_files_fire_date_column(conn, exports):
    path, reasons = exports / "другое_название.xlsx", exports / "причины.xlsx"
    with pytest.raises(FireDateNotFoundError) as error:
        load_files(conn, LoadFiles(path, reasons))
    assert error.value.candidates == ["Адрес места проживания"]
    with pytest.raises(ValueError, match="нет колонки «Опечатка»"):
        load_files(conn, LoadFiles(path, reasons, fire_date="Опечатка"))
    named = LoadFiles(path, reasons, fire_date="Адрес места проживания")
    assert load_files(conn, named).number == 1


def test_load_files_without_dates(conn, exports, monkeypatch):
    monkeypatch.setattr(loader, "latest_event", lambda frame: None)
    with pytest.raises(loader.NoDatesError):
        load_files(conn, LoadFiles(exports / "сентябрь.xlsx", exports / "причины.xlsx"))
