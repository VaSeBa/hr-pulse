import argparse
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    __version__ = version("hr-pulse")
except PackageNotFoundError:
    # Нет метаданных: код запущен без установки или из exe
    __version__ = "0.0.0+unknown"


def main() -> None:
    """Точка входа приложения: команда hr-pulse вызывает эту функцию."""
    parser = argparse.ArgumentParser(prog="hr-pulse", description="Кадровая аналитика")
    parser.add_argument("--version", action="version", version=f"HR Pulse v{__version__}")
    parser.add_argument("--db", type=Path, help="другой файл базы, например для пробы")
    args = parser.parse_args()

    # Импорт здесь, а не вверху: командам без окна библиотека Qt не нужна
    from hr_pulse.ui.app import run

    raise SystemExit(run(args.db))
