from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings

from gui.bootstrap import app_data_dir, default_output_dir, links_file_default


def settings() -> QSettings:
    path = str(app_data_dir() / "settings.ini")
    return QSettings(path, QSettings.Format.IniFormat)


def load_theme() -> str:
    value = settings().value("ui/theme", "dark")
    return value if value in ("light", "dark") else "dark"


def save_theme(theme: str) -> None:
    store = settings()
    store.setValue("ui/theme", theme)
    store.sync()


def load_geometry() -> QByteArray | None:
    value = settings().value("ui/geometry")
    return value if isinstance(value, QByteArray) else None


def save_geometry(data: QByteArray) -> None:
    store = settings()
    store.setValue("ui/geometry", data)
    store.sync()


def last_output_dir() -> Path:
    value = settings().value("paths/output")
    if value:
        path = Path(str(value))
        if path.is_dir():
            return path
    return default_output_dir()


def save_output_dir(path: str | Path) -> None:
    store = settings()
    store.setValue("paths/output", str(path))
    store.sync()


def last_links_file() -> Path:
    value = settings().value("paths/links")
    if value:
        return Path(str(value))
    return links_file_default()


def save_links_file(path: str | Path) -> None:
    store = settings()
    store.setValue("paths/links", str(path))
    store.sync()


def last_url() -> str:
    return str(settings().value("forms/last_url", "") or "")


def save_last_url(url: str) -> None:
    store = settings()
    store.setValue("forms/last_url", url)
    store.sync()


def load_error_mode() -> str:
    value = str(settings().value("ui/error_mode", "user") or "user").lower()
    return value if value in ("user", "developer") else "user"


def save_error_mode(mode: str) -> None:
    clean = mode if mode in ("user", "developer") else "user"
    store = settings()
    store.setValue("ui/error_mode", clean)
    store.sync()


def load_compatible_filenames() -> bool:
    raw = settings().value("downloads/compatible_filenames", False)
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def save_compatible_filenames(enabled: bool) -> None:
    store = settings()
    store.setValue("downloads/compatible_filenames", bool(enabled))
    store.sync()
