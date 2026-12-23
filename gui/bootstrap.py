"""Runtime setup for the GUI. Path helpers live in core.paths."""

from __future__ import annotations

import logging
import sys
import traceback

from core.paths import (
    APP_AUTHOR,
    APP_NAME,
    APP_VERSION,
    DEV_FFMPEG,
    app_data_dir,
    configure_webdriver_cache,
    default_output_dir,
    get_ffmpeg_path,
    icon_path,
    is_frozen,
    links_file_gui as links_file_default,
    log_file_path,
    resource_path,
    temp_links_file_gui as temp_links_file,
)

__all__ = [
    "APP_AUTHOR",
    "APP_NAME",
    "APP_VERSION",
    "DEV_FFMPEG",
    "app_data_dir",
    "apply_cli_runtime_patches",
    "configure_webdriver_cache",
    "default_output_dir",
    "get_ffmpeg_path",
    "icon_path",
    "install_excepthook",
    "is_frozen",
    "links_file_default",
    "log_file_path",
    "resource_path",
    "setup_environment",
    "setup_logging",
    "temp_links_file",
]


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("dragon")
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)
    handle = logging.FileHandler(log_file_path(), encoding="utf-8")
    handle.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handle)
    return logger


def install_excepthook(logger: logging.Logger) -> None:
    def _hook(exc_type, exc, tb):
        logger.error("Unhandled exception\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        try:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.critical(
                None,
                APP_NAME,
                "Something went wrong. Details were saved to the log file.\n\n"
                f"{exc_type.__name__}: {exc}",
            )
        except Exception:
            pass

    sys.excepthook = _hook


def apply_cli_runtime_patches(output_dir: str | None = None) -> None:
    import config

    ffmpeg = get_ffmpeg_path()
    config.ffmpeg_path = ffmpeg
    from pathlib import Path

    out = str(Path(output_dir) if output_dir else default_output_dir())
    config.mach_output_path = out


def setup_environment() -> logging.Logger:
    configure_webdriver_cache()
    logger = setup_logging()
    install_excepthook(logger)
    apply_cli_runtime_patches()
    logger.info(
        "Dragon GUI %s starting (frozen=%s, ffmpeg=%s)",
        APP_VERSION,
        is_frozen(),
        get_ffmpeg_path(),
    )
    return logger
