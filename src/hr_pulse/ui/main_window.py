from contextlib import suppress
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hr_pulse import __version__
from hr_pulse.db.storage import DEFAULT_DB
from hr_pulse.ui.load_page import LoadPage
from hr_pulse.ui.pages import HomePage, placeholder
from hr_pulse.ui.theme import (
    DARK,
    SETTINGS_FILE,
    build_qss,
    load_theme,
    other_theme,
    save_theme,
)

Page = tuple[str, QWidget]  # страница: (название в меню, виджет)


def fill_menu(menu: QListWidget, stack: QStackedWidget, pages: list[Page]) -> None:
    """Добавить каждую страницу и в меню, и в стопку."""
    for name, page in pages:
        menu.addItem(name)
        stack.addWidget(page)


class MainWindow(QMainWindow):
    """Главное окно: слева меню, справа заголовок и выбранная страница."""

    def __init__(self, db_path: Path = DEFAULT_DB, settings_path: Path = SETTINGS_FILE) -> None:
        super().__init__()
        self.setWindowTitle(f"HR Pulse {__version__}")
        self.resize(1000, 640)

        self.home = HomePage(db_path)
        self.load_page = LoadPage(db_path)
        self.load_page.loaded.connect(self.home.refresh)  # новые данные — новая записка

        self.pages: list[Page] = [
            ("Главная", self.home),
            ("Загрузка", self.load_page),
            ("ССЧ", placeholder("Здесь будет ввод среднесписочной численности (шаг 9.4).")),
            ("Текучесть", placeholder("Здесь будет таблица текучести (шаг 9.5).")),
        ]
        self.menu = QListWidget()
        self.menu.setObjectName("menu")  # имя, по которому виджет находит style.qss
        self.title = QLabel()
        self.title.setObjectName("title")
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("theme")
        self.stack = QStackedWidget()
        self.build_layout()

        fill_menu(self.menu, self.stack, self.pages)
        self.menu.currentRowChanged.connect(self.show_page)
        self.menu.setCurrentRow(0)  # выбрать «Главную»: сработает тот же сигнал

        self.settings_path = settings_path
        self.theme = load_theme(settings_path)
        self.apply_theme()
        self.theme_button.clicked.connect(self.switch_theme)

    def build_layout(self) -> None:
        """Расставить виджеты по местам."""
        left = QVBoxLayout()
        left.addWidget(self.menu, 1)
        left.addWidget(self.theme_button)
        hint = QLabel("Данные обрабатываются\nлокально")
        hint.setObjectName("hint")
        left.addWidget(hint)

        right = QVBoxLayout()
        right.addWidget(self.title)
        right.addWidget(self.stack, 1)  # всё свободное место — странице

        center = QWidget()
        columns = QHBoxLayout(center)
        columns.setContentsMargins(24, 24, 24, 24)
        columns.setSpacing(24)
        columns.addLayout(left, 1)  # меню — одна доля ширины
        columns.addLayout(right, 4)  # страница — четыре
        self.setCentralWidget(center)

    def show_page(self, index: int) -> None:
        """Показать страницу с этим номером и её название."""
        name, _page = self.pages[index]
        self.stack.setCurrentIndex(index)
        self.title.setText(name)

    def switch_theme(self) -> None:
        """Сменить тему на другую и запомнить её."""
        self.theme = other_theme(self.theme)
        self.apply_theme()
        with suppress(OSError):  # не получилось записать файл — тема всё равно сменилась
            save_theme(self.theme, self.settings_path)

    def apply_theme(self) -> None:
        """Покрасить окно в текущую тему."""
        dark = self.theme == DARK
        scheme = Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light
        QGuiApplication.styleHints().setColorScheme(scheme)  # рамка окна, где система это умеет
        self.setStyleSheet(build_qss(self.theme))
        self.theme_button.setText("Светлая тема" if dark else "Тёмная тема")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — имя задаёт Qt
        """Окно закрывают: если идёт загрузка, дождаться её конца."""
        self.load_page.wait()
        super().closeEvent(event)
