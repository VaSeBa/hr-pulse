"""Тесты тем оформления: src/hr_pulse/ui/theme.py и кнопка темы в окне."""

import pytest
from PySide6.QtGui import QFontDatabase

from hr_pulse.ui.main_window import MainWindow
from hr_pulse.ui.theme import (
    DARK,
    LIGHT,
    THEMES,
    build_qss,
    fill_tokens,
    load_fonts,
    load_theme,
    other_theme,
    save_theme,
)


@pytest.fixture
def window(qapp, tmp_path):
    return MainWindow(tmp_path / "нет.db", tmp_path / "ui.json")


# --- Задача 1 ---
def test_fill_tokens_one():
    assert fill_tokens("color: <text>;", {"text": "#111111"}) == "color: #111111;"


def test_fill_tokens_several():
    colors = {"text": "#111111", "card": "#222222"}
    assert fill_tokens("<card> <text> <card>", colors) == "#222222 #111111 #222222"


def test_fill_tokens_similar_names():
    colors = {"text": "#111111", "text_muted": "#333333"}
    assert fill_tokens("<text_muted> <text>", colors) == "#333333 #111111"


def test_fill_tokens_no_marks():
    assert fill_tokens("padding: 8px;", {"text": "#111111"}) == "padding: 8px;"


# --- Задача 2 ---
def test_switch_other_theme():
    assert other_theme(LIGHT) == DARK
    assert other_theme(DARK) == LIGHT


def test_switch_button(window):
    assert window.theme == LIGHT
    window.theme_button.click()
    assert window.theme == DARK
    assert window.theme_button.text() == "Светлая тема"


def test_switch_button_twice(window):
    window.theme_button.click()
    window.theme_button.click()
    assert window.theme == LIGHT
    assert window.theme_button.text() == "Тёмная тема"


def test_switch_is_remembered(window, tmp_path):
    window.theme_button.click()
    again = MainWindow(tmp_path / "нет.db", tmp_path / "ui.json")  # «второй запуск»
    assert again.theme == DARK


# --- Готовый код ---
@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_style_has_no_marks_left(theme):
    body = build_qss(theme).split("*/", 1)[1]  # в первом комментарии <имя> — пояснение
    assert "<" not in body


def test_themes_have_same_names():
    assert THEMES[LIGHT].keys() == THEMES[DARK].keys()


def luminance(color):
    """Яркость цвета по формуле WCAG: 0 — чёрный, 1 — белый."""
    parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize(
    ("front", "back"),
    [
        ("text", "background"),
        ("text", "card"),
        ("text_muted", "background"),
        ("link", "background"),
        ("link", "card"),
        ("button_text", "button"),
        ("button_text", "button_hover"),
    ],
)
def test_text_is_readable(theme, front, back):
    low, high = sorted(luminance(THEMES[theme][name]) for name in (front, back))
    assert (high + 0.05) / (low + 0.05) >= 4.5


@pytest.mark.parametrize("text", ["", "не json", "[]", "{}", '{"theme": "розовая"}'])
def test_load_theme_bad_file(tmp_path, text):
    path = tmp_path / "ui.json"
    path.write_text(text, encoding="utf-8")
    assert load_theme(path) == LIGHT


def test_save_and_load_theme(tmp_path):
    path = tmp_path / "новая" / "ui.json"
    assert load_theme(path) == LIGHT  # файла ещё нет
    save_theme(DARK, path)
    assert load_theme(path) == DARK


def test_load_fonts(qapp):
    load_fonts()
    assert "Inter" in QFontDatabase.families()
