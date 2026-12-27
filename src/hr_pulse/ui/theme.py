import json
from pathlib import Path

from PySide6.QtGui import QFontDatabase

RESOURCES = Path(__file__).parents[1] / "resources"
SETTINGS_FILE = Path("data") / "ui_settings.json"

LIGHT = "light"
DARK = "dark"

# Одни и те же имена, разные цвета. Поменять цвет во всей программе — поменять строку здесь
THEMES: dict[str, dict[str, str]] = {
    LIGHT: {  # «Лес и янтарь»
        "background": "#F7F5F0",
        "card": "#FFFFFF",
        "border": "#DDD7C9",
        "text": "#1F2A2E",
        "text_muted": "#5B6B70",
        "link": "#2F5D50",
        "button": "#2F5D50",
        "button_hover": "#264B41",
        "button_text": "#FFFFFF",
        "accent": "#E0A458",
    },
    DARK: {  # «Индиго и коралл»
        "background": "#14161F",
        "card": "#1E2130",
        "border": "#343950",
        "text": "#E8E9F0",
        "text_muted": "#9AA0B4",
        "link": "#8B97FF",
        "button": "#6C7BFF",
        "button_hover": "#8B97FF",
        "button_text": "#14161F",
        "accent": "#FF8A65",
    },
}


def fill_tokens(template: str, colors: dict[str, str]) -> str:
    """Подставить цвета вместо <имён>. (Задача 1.)"""
    result = template
    for name, color in colors.items():
        result = result.replace(f"<{name}>", color)
    return result


def build_qss(theme: str) -> str:
    """Готовый стиль окна для темы."""
    template = (RESOURCES / "style.qss").read_text(encoding="utf-8")
    return fill_tokens(template, THEMES[theme])


def other_theme(current: str) -> str:
    """Светлая → тёмная, тёмная → светлая. (Задача 2.)"""
    if current == LIGHT:
        return DARK
    return LIGHT


def load_theme(path: Path = SETTINGS_FILE) -> str:
    """Тема с прошлого запуска. Файла нет или он испорчен — светлая."""
    try:
        theme = json.loads(path.read_text(encoding="utf-8"))["theme"]
    except (OSError, ValueError, KeyError, TypeError):
        return LIGHT
    return DARK if theme == DARK else LIGHT


def save_theme(theme: str, path: Path = SETTINGS_FILE) -> None:
    """Запомнить тему до следующего запуска."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"theme": theme}), encoding="utf-8")


def load_fonts() -> None:
    """Подключить Inter из папки программы: в системе его может не быть."""
    for file in (RESOURCES / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(file))
