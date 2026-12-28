"""Paths for ffmpeg, app data, and output. Safe in both CLI and frozen GUI."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from shutil import which

APP_NAME = "Dragon"
APP_VERSION = "2.2.0"
APP_AUTHOR = "Tushar Kumar"
DEV_FFMPEG = Path(r"C:\ffmpeg_for_python\ffmpeg.exe")


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def project_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def meipass_dir() -> Path | None:
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return None


def resource_path(*parts: str) -> Path:
    """Find bundled files: PyInstaller _MEIPASS first, then project root."""
    bundle = meipass_dir()
    if bundle is not None:
        candidate = bundle.joinpath(*parts)
        if candidate.exists():
            return candidate
        if len(parts) == 1:
            leaf = bundle / Path(parts[0]).name
            if leaf.exists():
                return leaf
    candidate = project_root().joinpath(*parts)
    if candidate.exists():
        return candidate
    assets = project_root() / "assets" / Path(*parts).name
    if assets.exists():
        return assets
    return candidate


def app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        path = base / APP_NAME
    else:
        path = Path.home() / ".dragon"
    path.mkdir(parents=True, exist_ok=True)
    (path / "webdriver").mkdir(exist_ok=True)
    (path / "logs").mkdir(exist_ok=True)
    return path


def log_file_path() -> Path:
    return app_data_dir() / "logs" / "dragon.log"


def get_ffmpeg_path() -> str:
    bundled = resource_path("ffmpeg.exe")
    if bundled.is_file():
        return str(bundled)
    if DEV_FFMPEG.is_file():
        return str(DEV_FFMPEG)
    found = which("ffmpeg")
    if found:
        return found
    return str(DEV_FFMPEG)


def icon_path() -> Path:
    return resource_path("assets", "dragon.ico")


def logo_png_path() -> Path:
    return resource_path("assets", "dragon.png")


def logo_svg_path() -> Path:
    return resource_path("assets", "dragon.svg")


def default_output_dir() -> Path:
    if "REPLIT_ENVIRONMENT" in os.environ:
        path = project_root() / "downloads"
        path.mkdir(exist_ok=True)
        return path
    path = Path.home() / "Downloads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def links_file_cli() -> Path:
    return Path("ytlinks.txt")


def links_file_gui() -> Path:
    return app_data_dir() / "ytlinks.txt"


def temp_links_file_cli() -> Path:
    return Path("temp_links.txt")


def temp_links_file_gui() -> Path:
    return app_data_dir() / "temp_links.txt"


def bookmarks_file_gui() -> Path:
    return app_data_dir() / "bookmarks.json"


def configure_webdriver_cache() -> Path:
    cache = app_data_dir() / "webdriver"
    os.environ["WDM_LOCAL"] = "1"
    os.environ["WDM_CACHE"] = str(cache)
    return cache
