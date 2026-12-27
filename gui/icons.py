"""Crisp, lightweight inline SVG vector icons rendered via QtSvg (zero external assets)."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVGS: dict[str, str] = {
    "single": (
        '<circle cx="12" cy="12" r="9"/>'
        '<polygon points="10,8 16,12 10,16" fill="{color}" stroke="none"/>'
    ),
    "batch": (
        '<polygon points="12,3 3,8 12,13 21,8"/>'
        '<polyline points="3,12.5 12,17.5 21,12.5"/>'
        '<polyline points="3,17 12,22 21,17"/>'
    ),
    "playlist": (
        '<line x1="4" y1="6" x2="15" y2="6"/>'
        '<line x1="4" y1="12" x2="15" y2="12"/>'
        '<line x1="4" y1="18" x2="11" y2="18"/>'
        '<polygon points="16,13 21,16 16,19" fill="{color}" stroke="none"/>'
    ),
    "bookmark": (
        '<path d="M6 4h12a1 1 0 0 1 1 1v16l-7-4-7 4V5a1 1 0 0 1 1-1z"/>'
    ),
    "audio": (
        '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/>'
        '<rect x="3" y="14" width="4" height="6" rx="2"/>'
        '<rect x="17" y="14" width="4" height="6" rx="2"/>'
    ),
    "convert": (
        '<polyline points="17,2 21,6 17,10"/>'
        '<path d="M3 11V9a3 3 0 0 1 3-3h15"/>'
        '<polyline points="7,22 3,18 7,14"/>'
        '<path d="M21 13v2a3 3 0 0 1-3 3H3"/>'
    ),
    "tools": (
        '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.3 2.3-2-2 2.3-2.3z"/>'
    ),
    "settings": (
        '<line x1="4" y1="7" x2="20" y2="7"/>'
        '<line x1="4" y1="17" x2="20" y2="17"/>'
        '<circle cx="9" cy="7" r="2.2" fill="{color}"/>'
        '<circle cx="15" cy="17" r="2.2" fill="{color}"/>'
    ),
    "download": (
        '<path d="M12 4v11"/>'
        '<polyline points="7,10 12,15 17,10"/>'
        '<path d="M5 19h14"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="6.5"/>'
        '<line x1="16" y1="16" x2="20.5" y2="20.5"/>'
    ),
    "folder": (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>'
    ),
    "open": (
        '<polygon points="7,5 19,12 7,19" fill="{color}" stroke="none"/>'
    ),
    "pause": (
        '<rect x="6" y="4" width="4" height="16" rx="1" fill="{color}" stroke="none"/>'
        '<rect x="14" y="4" width="4" height="16" rx="1" fill="{color}" stroke="none"/>'
    ),
    "copy": (
        '<rect x="9" y="9" width="11" height="11" rx="2"/>'
        '<path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>'
    ),
    "cancel": (
        '<circle cx="12" cy="12" r="9"/>'
        '<line x1="9" y1="9" x2="15" y2="15"/>'
        '<line x1="15" y1="9" x2="9" y2="15"/>'
    ),
    "trash": (
        '<polyline points="3,6 5,6 21,6"/>'
        '<path d="M8 6V4h8v2"/>'
        '<path d="M6 6l1 14a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-14"/>'
    ),
    "export": (
        '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/>'
        '<polyline points="14,3 14,9 20,9"/>'
        '<line x1="8" y1="14" x2="16" y2="14"/>'
    ),
}

_CACHE: dict[tuple[str, str, int], QIcon] = {}


def svg_icon(name: str, color: str = "#c9d1d9", size: int = 18) -> QIcon:
    """Return a cached HiDPI-ready QIcon rendered from an inline SVG definition."""
    key = (name, color, size)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    body = _SVGS.get(name, "").format(color=color)
    if not body:
        return QIcon()
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    dpr = 2
    pixmap = QPixmap(size * dpr, size * dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size * dpr, size * dpr))
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    icon = QIcon(pixmap)
    _CACHE[key] = icon
    return icon
