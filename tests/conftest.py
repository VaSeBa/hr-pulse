import os

import pytest

# Окна в тестах не показываем: Qt рисует их в памяти. Строка нужна до запуска Qt
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    """Одно приложение Qt на все тесты: второе создать нельзя."""
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
