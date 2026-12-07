"""Vector icon set, rendered from inline SVG so no image files are needed."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS: dict[str, str] = {
    "home": '<path d="M3 10.6 12 3l9 7.6"/><path d="M5.2 9.6V21h13.6V9.6"/>'
            '<path d="M9.6 21v-6.2h4.8V21"/>',
    "check-square": '<rect x="3" y="3" width="18" height="18" rx="4.5"/>'
                    '<path d="m7.6 12.2 3.2 3.2 5.8-6.4"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12"/>'
            '<circle cx="4" cy="6" r="1.3"/><circle cx="4" cy="12" r="1.3"/>'
            '<circle cx="4" cy="18" r="1.3"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="3.4"/>'
                '<path d="M8 2.8v4M16 2.8v4M3 10.2h18"/>'
                '<circle cx="8.2" cy="14.4" r="1"/><circle cx="12" cy="14.4" r="1"/>'
                '<circle cx="15.8" cy="14.4" r="1"/><circle cx="8.2" cy="18" r="1"/>'
                '<circle cx="12" cy="18" r="1"/>',
    "repeat": '<path d="M17 2.6 20.6 6 17 9.4"/><path d="M3.6 11.4V9.2A3.2 3.2 0 0 1 6.8 6h13.8"/>'
              '<path d="M7 21.4 3.4 18 7 14.6"/><path d="M20.4 12.6v2.2a3.2 3.2 0 0 1-3.2 3.2H3.4"/>',
    "target": '<circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="4.6"/>'
              '<circle cx="12" cy="12" r="1.1"/>',
    "chart": '<path d="M3.6 3v18h17"/><path d="m7 15.4 3.6-4.2 3 2.6L18.6 8"/>'
             '<circle cx="18.6" cy="8" r="1.2"/>',
    "note": '<path d="M6 3h8.4L19 7.6V21H6z"/><path d="M14.2 3v5h4.6"/>'
            '<path d="M9.4 12.6h6.4M9.4 16.2h4.4"/>',
    "settings": '<circle cx="12" cy="12" r="3.2"/>'
                '<path d="M19.5 14.3a1.8 1.8 0 0 0 .4 2l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.8 1.8 0 0 0-2 .4 1.8 1.8 0 0 0-1.1 1.7V21a2 2 0 1 1-4 0v-.1a1.8 1.8 0 0 0-1.8-1.8 1.8 1.8 0 0 0-.7.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.8 1.8 0 0 0-1.4-2.9H3a2 2 0 1 1 0-4h.1a1.8 1.8 0 0 0 1.7-1.1 1.8 1.8 0 0 0-.4-2l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.8 1.8 0 0 0 2 .4H9A1.8 1.8 0 0 0 10.2 3V3a2 2 0 1 1 4 0v.1a1.8 1.8 0 0 0 1.1 1.7 1.8 1.8 0 0 0 2-.4l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.8 1.8 0 0 0-.4 2V9a1.8 1.8 0 0 0 1.7 1.2H21a2 2 0 1 1 0 4h-.1a1.8 1.8 0 0 0-1.4 1.1z"/>',
    "flame": '<path d="M12 22c3.9 0 6.3-2.6 6.3-6 0-4.5-4.2-6.2-4.2-10.3 0-1.6-1.1-3.4-2.1-3.7 0 3-2.2 4.5-3.6 6.5C6.8 10.7 5.7 12.6 5.7 16c0 3.4 2.4 6 6.3 6z"/>'
              '<path d="M12 22c-1.8 0-3-1.2-3-3 0-1.8 1.5-2.6 1.5-4.5 1.1.7 4.5 2.5 4.5 4.5 0 1.8-1.2 3-3 3z"/>',
    "sun": '<circle cx="12" cy="12" r="4.1"/>'
           '<path d="M12 2.2v2.3M12 19.5v2.3M2.2 12h2.3M19.5 12h2.3'
           'M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M19.1 4.9l-1.6 1.6M6.5 17.5l-1.6 1.6"/>',
    "moon": '<path d="M20.6 14.4A8.6 8.6 0 0 1 9.6 3.4a8.6 8.6 0 1 0 11 11z"/>',
    "water": '<path d="M12 3.2s5.9 6.2 5.9 9.9a5.9 5.9 0 1 1-11.8 0c0-3.7 5.9-9.9 5.9-9.9z"/>'
             '<path d="M9.4 14.6a2.7 2.7 0 0 0 2.6 2.6"/>',
    "book": '<path d="M4 5.6A2.6 2.6 0 0 1 6.6 3H20v14.6H6.6A2.6 2.6 0 0 0 4 20.2z"/>'
            '<path d="M4 18.4V21h16"/><path d="M8.4 7.4h7.2"/>',
    "code": '<path d="m8 7.4-4.6 4.6L8 16.6M16 7.4l4.6 4.6L16 16.6M13.6 4l-3.2 16"/>',
    "shield": '<path d="M12 21.6s7.6-3.3 7.6-9.6V5.4L12 2.4 4.4 5.4V12c0 6.3 7.6 9.6 7.6 9.6z"/>'
              '<path d="m8.6 11.6 2.5 2.5 4.4-4.8"/>',
    "exercise": '<path d="M6.6 6.4v11.2M3.2 9v6M17.4 6.4v11.2M20.8 9v6M6.6 12h10.8"/>',
    "meditate": '<circle cx="12" cy="5.6" r="2.4"/>'
                '<path d="M12 9.2v3.6"/><path d="M5.8 21c0-3.9 2.7-6.1 6.2-6.1s6.2 2.2 6.2 6.1"/>'
                '<path d="M8.4 12.6 12 13.4l3.6-.8"/>',
    "nophone": '<rect x="6.2" y="2.6" width="11.6" height="18.8" rx="2.8"/>'
               '<path d="M10.4 5.4h3.2"/><path d="M4 3.2 20 20.8"/>',
    "clock": '<circle cx="12" cy="12" r="8.8"/><path d="M12 7.2v5.1l3.4 2"/>',
    "trophy": '<path d="M7.4 4h9.2v4.8a4.6 4.6 0 0 1-9.2 0z"/>'
              '<path d="M7.4 5.4H4.2v2a3.4 3.4 0 0 0 3.2 3.4M16.6 5.4h3.2v2a3.4 3.4 0 0 1-3.2 3.4"/>'
              '<path d="M12 13.4v3.2M8.6 21h6.8M9.8 21v-2.6h4.4V21"/>',
    "star": '<path d="m12 3 2.9 5.9 6.3.9-4.6 4.4 1.1 6.3L12 17.4l-5.7 3.1 1.1-6.3L2.8 9.8l6.3-.9z"/>',
    "crown": '<path d="M3 7.4l4.2 3.2L12 4.2l4.8 6.4L21 7.4l-2.1 12H5.1z"/>',
    "bolt": '<path d="M13.4 2 4.4 14h5.8l-1.2 8 9-12h-6z"/>',
    "badge": '<circle cx="12" cy="9" r="5.4"/><path d="m8.2 13.8-1.4 7.6L12 18.6l5.2 2.8-1.4-7.6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "check": '<path d="m5 12.6 4.6 4.6L19 7"/>',
    "edit": '<path d="M4 20h4.2L20 8.2 15.8 4 4 15.8z"/><path d="m14.2 5.6 4.2 4.2"/>',
    "trash": '<path d="M4 7h16M9.2 7V4.4h5.6V7M6 7l1 13h10l1-13"/>'
             '<path d="M10 11v5M14 11v5"/>',
    "search": '<circle cx="11" cy="11" r="6.8"/><path d="m20 20-3.9-3.9"/>',
    "filter": '<path d="M3 5h18l-7 8.2V20l-4 1.6v-8.4z"/>',
    "bell": '<path d="M18 9.2a6 6 0 1 0-12 0c0 5.8-2.4 6.8-2.4 6.8h16.8S18 15 18 9.2z"/>'
            '<path d="M10 19.6a2.2 2.2 0 0 0 4 0"/>',
    "pause": '<path d="M9 4.6v14.8M15 4.6v14.8"/>',
    "play": '<path d="M8 4.4 19 12 8 19.6z"/>',
    "archive": '<rect x="3" y="4" width="18" height="4.6" rx="1.6"/>'
               '<path d="M5 8.6V20h14V8.6"/><path d="M10 12.6h4"/>',
    "restore": '<path d="M4.2 12a7.8 7.8 0 1 0 2.9-6"/><path d="M4 4v5h5"/>',
    "download": '<path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M4 21h16"/>',
    "upload": '<path d="M12 15V3"/><path d="m7 7 5-5 5 5"/><path d="M4 21h16"/>',
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "chevron-left": '<path d="m14.2 6-6 6 6 6"/>',
    "chevron-right": '<path d="m9.8 6 6 6-6 6"/>',
    "chevron-down": '<path d="m6 9.8 6 6 6-6"/>',
    "spark": '<path d="m12 3 2.2 6.4 6.4 2.2-6.4 2.2L12 21l-2.2-6.2L3.4 12.6l6.4-2.2z"/>',
    "flag": '<path d="M5 21V4h8.6l-.8 3H20l-2 5 2 5H5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6.6 8-6.6s8 2.6 8 6.6"/>',
    "dot": '<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/>'
           '<circle cx="19" cy="12" r="1.5"/>',
    "sun-fill": '<circle cx="12" cy="12" r="4.6"/><path d="M12 2.4v2.2M12 19.4v2.2'
                'M2.4 12h2.2M19.4 12h2.2M5.2 5.2l1.6 1.6M17.2 17.2l1.6 1.6'
                'M18.8 5.2l-1.6 1.6M6.8 17.2l-1.6 1.6"/>',
    "grid": '<rect x="3.4" y="3.4" width="7" height="7" rx="2"/>'
            '<rect x="13.6" y="3.4" width="7" height="7" rx="2"/>'
            '<rect x="3.4" y="13.6" width="7" height="7" rx="2"/>'
            '<rect x="13.6" y="13.6" width="7" height="7" rx="2"/>',
    "heart": '<path d="M12 20.4S3.6 15.6 3.6 9.8A4.6 4.6 0 0 1 12 6.8a4.6 4.6 0 0 1 8.4 3c0 5.8-8.4 10.6-8.4 10.6z"/>',
    "arrow-right": '<path d="M4 12h15"/><path d="m13.4 6 6 6-6 6"/>',
    "refresh": '<path d="M20.4 11.4A8.4 8.4 0 1 0 12 20.4"/><path d="M20.4 4.4v7h-7"/>',
}


def svg_markup(name: str, color: str, width: float = 1.8) -> str:
    body = PATHS.get(name, PATHS["spark"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


_icon_cache: dict[tuple[str, str, int], QIcon] = {}


def icon(name: str, color: str = "#ffffff", size: int = 20) -> QIcon:
    key = (name, color, size)
    if key in _icon_cache:
        return _icon_cache[key]
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg_markup(name, color).encode("utf-8")))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pix.setDevicePixelRatio(scale)
    result = QIcon(pix)
    _icon_cache[key] = result
    return result


def clear_cache() -> None:
    _icon_cache.clear()


def app_icon() -> QIcon:
    """The window / taskbar icon, loaded from the packaged .ico when present."""
    from ..config import ASSETS_DIR

    for name in ("icon.ico", "icon.png"):
        candidate = ASSETS_DIR / name
        if candidate.exists():
            loaded = QIcon(str(candidate))
            if not loaded.isNull():
                return loaded
    return icon("spark", "#6c8cff", 64)
