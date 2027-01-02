import sqlite3
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hr_pulse.core.formats_1c import ru_date
from hr_pulse.db.journal import BackdatedLoadError, format_load, list_loads
from hr_pulse.db.loader import FireDateNotFoundError, LoadFiles, LoadReport, load_files
from hr_pulse.db.storage import DEFAULT_DB, connect

LABEL_WIDTH = 190
HISTORY_SHOWN = 5  # сколько последних загрузок показывать
LOAD = "Загрузить"
LOAD_ANYWAY = "Всё равно загрузить"


def history_text(db_path: Path) -> str:
    """Последние загрузки из журнала, новые сверху."""
    if not db_path.is_file():
        return "Загрузок ещё не было."
    try:
        with closing(connect(db_path)) as conn:
            loads = list_loads(conn)
    except sqlite3.Error as error:
        return f"Не удалось прочитать журнал: {error}"
    if not loads:
        return "Загрузок ещё не было."
    lines = [format_load(load) for load in reversed(loads[-HISTORY_SHOWN:])]
    return "\n".join(["Последние загрузки:", *lines])


def report_text(report: LoadReport, with_reference: bool) -> str:
    """Итог загрузки словами."""
    stats = report.stats
    lines = [
        f"Готово. Загрузка №{report.number}: данные на {ru_date(report.data_date)}.",
        f"Новых эпизодов: {stats.new}, изменилось: {stats.changed}, без изменений: {stats.same}.",
        f"Всего в базе: {report.total}.",
    ]
    if not with_reference:
        lines.append(
            "Справочник не выбран: новые увольнения без отметки «Входит / Не входит» "
            "в текучесть не попадут."
        )
    for reason, count in report.unknown.items():
        lines.append(f"Причины нет в справочнике: «{reason}» — {count}.")
    return "\n".join(lines)


class FilePicker(QWidget):
    """Строка выбора файла: подпись, имя файла и кнопка."""

    changed = Signal()

    def __init__(self, title: str) -> None:
        super().__init__()
        self.path: Path | None = None
        caption = QLabel(title)
        caption.setFixedWidth(LABEL_WIDTH)
        self.label = QLabel("не выбран")
        self.button = QPushButton("Выбрать…")
        self.button.setObjectName("pick")
        self.button.clicked.connect(self.choose)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(caption)
        row.addWidget(self.label, 1)
        row.addWidget(self.button)

    def choose(self) -> None:
        """Спросить файл у пользователя и запомнить его. (Задача 1.)"""
        name, _filter = QFileDialog.getOpenFileName(self, "Выберите файл", "", "Excel (*.xlsx)")
        if not name:
            return
        self.path = Path(name)
        self.label.setText(self.path.name)
        self.changed.emit()


class LoadWorker(QThread):
    """Загрузка в отдельном потоке: окно в это время не замирает."""

    done = Signal(object)  # получилось: LoadReport
    failed = Signal(object)  # не получилось: ошибка

    def __init__(self, db_path: Path, files: LoadFiles) -> None:
        super().__init__()
        self.db_path = db_path
        self.files = files

    def run(self) -> None:
        """Выполняется в другом потоке. Виджеты здесь не трогаем, только сигналы. (Задача 2.)"""
        try:
            with closing(connect(self.db_path)) as conn:
                report = load_files(conn, self.files)
        except Exception as error:  # любая ошибка должна дойти до окна
            self.failed.emit(error)
            return
        self.done.emit(report)


class LoadPage(QWidget):
    """Страница «Загрузка»: выбрать файлы, загрузить, увидеть итог."""

    loaded = Signal()  # в базе новые данные

    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        super().__init__()
        self.db_path = db_path
        self.worker: LoadWorker | None = None
        self.force = False

        self.employees = FilePicker("Сотрудники")
        self.reasons = FilePicker("Причины увольнений")
        self.reference = FilePicker("Справочник причин")
        self.reference.label.setText("не выбран (необязательно)")
        self.pickers = [self.employees, self.reasons, self.reference]
        self.fire_date = QLineEdit()
        self.fire_date.setPlaceholderText("Оставьте пустым: программа подскажет, если не узнает")
        self.button = QPushButton(LOAD)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # сколько осталось, неизвестно: полоска просто бежит
        self.progress.setTextVisible(False)
        self.text = QPlainTextEdit(history_text(db_path))
        self.text.setReadOnly(True)
        self.build_layout()

        for picker in self.pickers:
            picker.changed.connect(self.reset_force)
        self.fire_date.textChanged.connect(self.reset_force)
        self.button.clicked.connect(self.start)
        self.set_busy(False)

    def build_layout(self) -> None:
        """Расставить виджеты по местам."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        for picker in self.pickers:
            layout.addWidget(picker)

        caption = QLabel("Колонка с датой\nувольнения")
        caption.setFixedWidth(LABEL_WIDTH)
        row = QHBoxLayout()
        row.addWidget(caption)
        row.addWidget(self.fire_date, 1)
        layout.addLayout(row)

        layout.addWidget(self.button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.progress)
        layout.addWidget(self.text, 1)

    def start(self) -> None:
        """Нажали «Загрузить»: запустить поток. (Задача 2.)"""
        files = LoadFiles(
            employees=self.employees.path,
            reasons=self.reasons.path,
            reference=self.reference.path,
            fire_date=self.fire_date.text().strip() or None,
            force=self.force,
        )
        self.set_busy(True)
        self.text.setPlainText("Читаю файлы и записываю в базу…")
        self.worker = LoadWorker(self.db_path, files)
        self.worker.failed.connect(self.show_error)
        self.worker.done.connect(self.show_report)
        self.worker.start()

    def show_report(self, report: LoadReport) -> None:
        """Поток закончил удачно."""
        self.reset_force()
        self.set_busy(False)
        result = report_text(report, with_reference=self.reference.path is not None)
        self.text.setPlainText(f"{result}\n\n{history_text(self.db_path)}")
        self.loaded.emit()

    def show_error(self, error: Exception) -> None:
        """Поток закончил ошибкой: объяснить, что делать. База не изменилась."""
        message = f"Не получилось загрузить: {error}."
        self.force = isinstance(error, BackdatedLoadError)
        if self.force:
            message = (
                f"Загрузка остановлена: {error}\n\n"
                f"Если это исправленная выгрузка и вы уверены, нажмите «{LOAD_ANYWAY}»."
            )
        elif isinstance(error, FireDateNotFoundError) and error.candidates:
            column = error.candidates[0]
            self.fire_date.setText(column)
            message = (
                f"Не нашлась колонка «Дата увольнения». Даты есть в колонке «{column}».\n\n"
                "Откройте файл и проверьте. Если это даты увольнения, нажмите «Загрузить» ещё раз."
            )
        self.set_busy(False)
        self.text.setPlainText(message)

    def reset_force(self) -> None:
        """Выбор изменился: прежнее «всё равно» больше не действует."""
        self.force = False
        self.update_button()

    def set_busy(self, busy: bool) -> None:
        """Во время загрузки выбирать файлы и нажимать «Загрузить» нельзя."""
        for widget in (*self.pickers, self.fire_date):
            widget.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.update_button(busy)

    def update_button(self, busy: bool = False) -> None:
        """Кнопка доступна, когда выбраны два обязательных файла."""
        ready = self.employees.path is not None and self.reasons.path is not None
        self.button.setEnabled(ready and not busy)
        self.button.setText(LOAD_ANYWAY if self.force else LOAD)

    def wait(self) -> None:
        """Дождаться потока, если он ещё работает."""
        if self.worker is not None:
            self.worker.wait()
