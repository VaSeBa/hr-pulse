from pathlib import Path

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hr_pulse import __version__
from hr_pulse.db.storage import DEFAULT_DB
from hr_pulse.ui.pages import HomePage, placeholder

Page = tuple[str, QWidget]  # страница: (название в меню, виджет)


def fill_menu(menu: QListWidget, stack: QStackedWidget, pages: list[Page]) -> None:
    """Добавить каждую страницу и в меню, и в стопку. (Задача 1.)"""
    for name, page in pages:
        menu.addItem(name)
        stack.addWidget(page)


class MainWindow(QMainWindow):
    """Главное окно: слева меню, справа заголовок и выбранная страница."""

    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        super().__init__()
        self.setWindowTitle(f"HR Pulse {__version__}")
        self.resize(1000, 640)

        self.pages: list[Page] = [
            ("Главная", HomePage(db_path)),
            ("Загрузка", placeholder("Здесь будет загрузка выгрузки из 1С (шаг 9.3).")),
            ("ССЧ", placeholder("Здесь будет ввод среднесписочной численности (шаг 9.4).")),
            ("Текучесть", placeholder("Здесь будет таблица текучести (шаг 9.5).")),
        ]
        self.menu = QListWidget()
        self.title = QLabel()
        self.stack = QStackedWidget()
        self.build_layout()

        fill_menu(self.menu, self.stack, self.pages)
        self.menu.currentRowChanged.connect(self.show_page)  # ①
        self.menu.setCurrentRow(0)  # выбрать «Главную»: сработает тот же сигнал

    def build_layout(self) -> None:
        """Расставить виджеты по местам."""
        left = QVBoxLayout()
        left.addWidget(self.menu, 1)
        left.addWidget(QLabel("Данные обрабатываются\nлокально"))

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
        """Показать страницу с этим номером и её название. (Задача 2.)"""
        name, _page = self.pages[index]
        self.stack.setCurrentIndex(index)
        self.title.setText(name)
