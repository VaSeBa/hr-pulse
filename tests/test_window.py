"""Тесты окна: src/hr_pulse/ui. Окна на экране не появляются."""

import sqlite3

import pytest
from PySide6.QtWidgets import QLabel, QListWidget, QStackedWidget

from hr_pulse import __version__, main
from hr_pulse.db.storage import connect
from hr_pulse.ui.main_window import MainWindow, fill_menu
from hr_pulse.ui.pages import NO_DATA_TEXT, HomePage, memo_text


@pytest.fixture
def filled(qapp):
    """Меню и стопка после fill_menu с двумя страницами."""
    menu, stack = QListWidget(), QStackedWidget()
    pages = [("Кошки", QLabel("мяу")), ("Собаки", QLabel("гав"))]
    fill_menu(menu, stack, pages)
    return menu, stack, pages


@pytest.fixture
def window(qapp, tmp_path):
    return MainWindow(tmp_path / "нет.db")


def add_episode(path):
    conn = connect(path)
    with conn:
        conn.execute(
            "INSERT INTO episodes (tab_number, snils, top_department, hire_date, fire_date, "
            "counts_in_turnover) VALUES ('T1', 'S1', 'ОП А', '2024-01-10', '2026-10-15', 1)"
        )
    conn.close()


# --- Задача 1 ---
def test_fill_menu_names(filled):
    menu, _stack, _pages = filled
    assert [menu.item(i).text() for i in range(menu.count())] == ["Кошки", "Собаки"]


def test_fill_menu_pages(filled):
    _menu, stack, pages = filled
    assert stack.count() == 2
    assert [stack.widget(i) for i in range(2)] == [page for _name, page in pages]


# --- Задача 2 ---
def test_window_starts_at_home(window):
    assert window.menu.currentRow() == 0
    assert window.title.text() == "Главная"


@pytest.mark.parametrize(
    ("row", "name"), [(1, "Загрузка"), (2, "ССЧ"), (3, "Текучесть")], ids=["1", "2", "3"]
)
def test_window_switches_page(window, row, name):
    window.menu.setCurrentRow(row)  # то же, что щелчок по пункту
    assert window.title.text() == name
    assert window.stack.currentIndex() == row


def test_window_returns_home(window):
    window.menu.setCurrentRow(3)
    window.menu.setCurrentRow(0)
    assert window.title.text() == "Главная"
    assert window.stack.currentIndex() == 0


# --- Готовый код ---
def test_memo_text_without_db(tmp_path):
    path = tmp_path / "нет.db"
    assert memo_text(path) == NO_DATA_TEXT
    assert not path.exists()  # просмотр не создаёт базу


def test_memo_text_empty_db(tmp_path):
    path = tmp_path / "пустая.db"
    connect(path).close()
    assert memo_text(path) == NO_DATA_TEXT


def test_memo_text_broken_db(tmp_path):
    path = tmp_path / "сломана.db"
    path.write_text("это не база данных, а обычный текст " * 50, encoding="utf-8")
    with pytest.raises(sqlite3.DatabaseError):
        connect(path)
    assert memo_text(path).startswith("Не удалось собрать записку")


def test_home_refresh_button(qapp, tmp_path):
    path = tmp_path / "база.db"
    page = HomePage(path)
    assert page.text.toPlainText() == NO_DATA_TEXT
    add_episode(path)
    page.button.click()
    assert "текучесть за 10.2026" in page.text.toPlainText()


def test_version(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["hr-pulse", "--version"])
    with pytest.raises(SystemExit) as stop:
        main()
    assert stop.value.code == 0
    assert __version__ in capsys.readouterr().out
