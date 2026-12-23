from gui.bootstrap import setup_environment
from gui.main_window import run as run_window


def run() -> int:
    setup_environment()
    return run_window()
