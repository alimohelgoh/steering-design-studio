"""Colour desktop icon set (inline SVG, rendered with QtSvg at any DPI)."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_PAGE = '<path d="M5.5 2.5h9l4 4v15h-13z" fill="#FFFFFF" stroke="#7D8796"/><path d="M14.5 2.5v4h4" fill="#E9EDF2" stroke="#7D8796"/>'

_SVG = {
    "new": _PAGE + '<circle cx="17" cy="17" r="5" fill="#2E9E44" stroke="#22803A"/>'
                   '<path d="M17 14.3v5.4M14.3 17h5.4" stroke="#fff" stroke-width="1.8"/>',
    "open": '<path d="M2.5 5.5h6l2 2h10v12h-18z" fill="#E3AE3A" stroke="#B5831A"/>'
            '<path d="M2.5 19.5l3-9h17l-3 9z" fill="#F7CF5C" stroke="#B5831A" stroke-linejoin="round"/>',
    "save": '<rect x="3.5" y="3.5" width="17" height="17" rx="1.5" fill="#3D72C8" stroke="#24539F"/>'
            '<rect x="7" y="3.5" width="10" height="6" fill="#FFFFFF" stroke="#24539F"/>'
            '<rect x="13.5" y="4.8" width="2" height="3.4" fill="#3D72C8"/>'
            '<rect x="6.5" y="12.5" width="11" height="8" fill="#DCE7F7" stroke="#24539F"/>',
    "saveas": '<rect x="2.5" y="3.5" width="15" height="15" rx="1.5" fill="#3D72C8" stroke="#24539F"/>'
              '<rect x="5.5" y="3.5" width="9" height="5" fill="#FFFFFF" stroke="#24539F"/>'
              '<rect x="5.5" y="11.5" width="9" height="7" fill="#DCE7F7" stroke="#24539F"/>'
              '<path d="M13 21l1-3.5 6.5-6.5 2.5 2.5-6.5 6.5z" fill="#F0A030" stroke="#B36B12" stroke-linejoin="round"/>',
    "close": _PAGE + '<circle cx="16.5" cy="16.5" r="5" fill="#D9453B" stroke="#A92E26"/>'
                     '<path d="M14.6 14.6l3.8 3.8M18.4 14.6l-3.8 3.8" stroke="#fff" stroke-width="1.6"/>',
    "export": _PAGE + '<path d="M9 15h9" stroke="#2E9E44" stroke-width="2.2"/><path d="M15 11.5l4 3.5-4 3.5" '
                      'fill="none" stroke="#2E9E44" stroke-width="2.2" stroke-linejoin="round"/>',
    "recent": '<circle cx="12" cy="12" r="9" fill="#FFFFFF" stroke="#3D72C8" stroke-width="1.6"/>'
              '<path d="M12 6.5V12l3.5 2.5" fill="none" stroke="#24539F" stroke-width="1.8" stroke-linecap="round"/>',
    "run": '<circle cx="12" cy="12" r="10" fill="#2E9E44" stroke="#22803A"/><path d="M9.5 7.5l7 4.5-7 4.5z" fill="#fff"/>',
    "stop": '<rect x="4" y="4" width="16" height="16" rx="2.5" fill="#D9453B" stroke="#A92E26"/>'
            '<rect x="9" y="9" width="6" height="6" fill="#fff"/>',
    "reset": '<path d="M5 12a7 7 0 1 0 2.2-5.1" fill="none" stroke="#3D72C8" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M3.5 3.5v5h5" fill="none" stroke="#3D72C8" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>',
    "pdf": _PAGE + '<rect x="3" y="12" width="13" height="7" rx="1" fill="#D9453B"/>'
                   '<text x="9.5" y="17.6" font-size="5.6" font-family="Segoe UI, Arial" font-weight="bold" '
                   'fill="#fff" text-anchor="middle">PDF</text>',
    "excel": _PAGE + '<rect x="3" y="11" width="11" height="9" rx="1" fill="#1F7A43"/>'
                     '<path d="M5.5 13l6 5M11.5 13l-6 5" stroke="#fff" stroke-width="1.5"/>',
    "csv": _PAGE + '<path d="M8 10h8M8 13h8M8 16h8M8 19h5" stroke="#8A94A3" stroke-width="1.2"/>'
                   '<path d="M11.5 9v11" stroke="#8A94A3" stroke-width="1"/>',
    "image": '<rect x="2.5" y="4.5" width="19" height="15" rx="1" fill="#E7F1FC" stroke="#5E7FA8"/>'
             '<path d="M3 19l6-6.5 4 4 3-3 5 5.5z" fill="#3E9A52"/><circle cx="16.5" cy="9" r="2" fill="#F2B632"/>',
    "text": _PAGE + '<path d="M8 10h8M8 13h8M8 16h8M8 19h5" stroke="#5E7FA8" stroke-width="1.2"/>',
    "options": '<path d="M12 2.8l1.6 2.5 2.9-.8.5 3 2.8 1.2-1.3 2.7 1.3 2.7-2.8 1.2-.5 3-2.9-.8L12 21.2l-1.6-2.5-2.9.8-.5-3'
               '-2.8-1.2L5.5 12 4.2 9.3 7 8.1l.5-3 2.9.8z" fill="#8C96A3" stroke="#5F6976" stroke-linejoin="round"/>'
               '<circle cx="12" cy="12" r="3.2" fill="#fff" stroke="#5F6976"/>',
    "help": '<circle cx="12" cy="12" r="10" fill="#3D72C8" stroke="#24539F"/>'
            '<path d="M9.3 9.3a2.8 2.8 0 1 1 4 2.5c-.8.4-1.3 1-1.3 1.9v.6" fill="none" stroke="#fff" stroke-width="2" '
            'stroke-linecap="round"/><circle cx="12" cy="17.3" r="1.2" fill="#fff"/>',
    "about": '<circle cx="12" cy="12" r="10" fill="#3D72C8" stroke="#24539F"/>'
             '<path d="M12 10.5v7" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="7" r="1.4" fill="#fff"/>',
    "exit": '<path d="M5.5 5.5l13 13M18.5 5.5l-13 13" stroke="#D9453B" stroke-width="3.4" stroke-linecap="round"/>',
    "bug": '<ellipse cx="12" cy="13.5" rx="5" ry="6.5" fill="#C9572F" stroke="#8E3518"/>'
           '<circle cx="12" cy="6.5" r="2.6" fill="#5A3A2E"/><path d="M12 8v12" stroke="#8E3518"/>'
           '<path d="M7 11l-3.5-2M7 14.5H3M7.5 18l-3 2.5M17 11l3.5-2M17 14.5h4M16.5 18l3 2.5" stroke="#5A3A2E" stroke-width="1.4" stroke-linecap="round"/>',
    "license": _PAGE + '<circle cx="12" cy="13" r="3.6" fill="#F2B632" stroke="#B5831A"/>'
                       '<path d="M10 16l-1 5 3-1.6 3 1.6-1-5" fill="#D9453B" stroke="#A92E26" stroke-linejoin="round"/>',
    "project": _PAGE + '<circle cx="12" cy="14.5" r="4.4" fill="none" stroke="#2B65C1" stroke-width="1.6"/>'
                       '<circle cx="12" cy="14.5" r="1.1" fill="#2B65C1"/>'
                       '<path d="M12 15.6v3.2M11 14.2l-3.2-.9M13 14.2l3.2-.9" stroke="#2B65C1" stroke-width="1.3"/>',
    "pin": '<path d="M14.5 3.5l6 6-2.5.5-3.5 3.5.5 4-1.5 1.5-3.5-3.5-5 5-1-1 5-5-3.5-3.5L7 9.5l4 .5L14.5 6.5z" '
           'fill="#C9CED6" stroke="#6E7682" stroke-linejoin="round"/>',
    "pinned": '<path d="M9 3.5h6l-1 2v5l3 3v1.5H7V13.5l3-3v-5z" fill="#3D72C8" stroke="#24539F" stroke-linejoin="round"/>'
              '<path d="M12 15v6" stroke="#24539F" stroke-width="1.6" stroke-linecap="round"/>',
    "undo": '<path d="M9 8H15a5 5 0 0 1 0 10h-5" fill="none" stroke="#3D72C8" stroke-width="2.2" stroke-linecap="round"/>'
            '<path d="M9.5 4L5 8l4.5 4z" fill="#3D72C8" stroke="#3D72C8" stroke-linejoin="round"/>',
    "redo": '<path d="M15 8H9a5 5 0 0 0 0 10h5" fill="none" stroke="#3D72C8" stroke-width="2.2" stroke-linecap="round"/>'
            '<path d="M14.5 4L19 8l-4.5 4z" fill="#3D72C8" stroke="#3D72C8" stroke-linejoin="round"/>',
    "case": '<rect x="3.5" y="6.5" width="13" height="13" rx="1" fill="#FFFFFF" stroke="#5E7FA8"/>'
            '<path d="M6 16l3-4 2.5 2 3-5" fill="none" stroke="#2B65C1" stroke-width="1.6" stroke-linejoin="round"/>'
            '<circle cx="18" cy="6" r="4.5" fill="#2E9E44" stroke="#22803A"/>'
            '<path d="M18 3.8v4.4M15.8 6h4.4" stroke="#fff" stroke-width="1.6"/>',
    # plot toolbar (neutral line icons)
    "home": '<path d="M3.5 11.5L12 4l8.5 7.5" fill="none" stroke="#3B4350" stroke-width="1.7" stroke-linejoin="round"/>'
            '<path d="M6 10v10h4.5v-5.5h3V20H18V10" fill="none" stroke="#3B4350" stroke-width="1.7" stroke-linejoin="round"/>',
    "back": '<path d="M19 12H5.5M11 6l-6 6 6 6" fill="none" stroke="#3B4350" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "forward": '<path d="M5 12h13.5M13 6l6 6-6 6" fill="none" stroke="#3B4350" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "pan": '<path d="M12 3v18M3 12h18" stroke="#3B4350" stroke-width="1.7"/><path d="M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" '
           'fill="none" stroke="#3B4350" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/>',
    "zoom": '<circle cx="10" cy="10" r="6" fill="#E7F1FC" stroke="#3B4350" stroke-width="1.8"/>'
            '<path d="M14.5 14.5L20.5 20.5" stroke="#3B4350" stroke-width="2.4" stroke-linecap="round"/>'
            '<path d="M7.5 10h5M10 7.5v5" stroke="#3B4350" stroke-width="1.5"/>',
    "copy": '<rect x="8.5" y="7.5" width="11" height="13" rx="1" fill="#FFFFFF" stroke="#3B4350" stroke-width="1.5"/>'
            '<path d="M5.5 16.5V4.5a1 1 0 0 1 1-1h9" fill="none" stroke="#3B4350" stroke-width="1.5"/>',
    "wheel": '<circle cx="12" cy="12" r="8.5" fill="none" stroke="#2B65C1" stroke-width="2"/>'
             '<circle cx="12" cy="12" r="2.2" fill="none" stroke="#2B65C1" stroke-width="2"/>'
             '<path d="M12 14.2v6.3M9.9 11.3L4 9.6M14.1 11.3L20 9.6" stroke="#2B65C1" stroke-width="2"/>',
    "warn": '<path d="M12 3l10 17.5H2z" fill="#F2B632" stroke="#B5831A" stroke-linejoin="round"/>'
            '<path d="M12 9.5v5" stroke="#3D2E00" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="17.5" r="1.1" fill="#3D2E00"/>',
    "error": '<circle cx="12" cy="12" r="10" fill="#D9453B" stroke="#A92E26"/>'
             '<path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>',
    "ok": '<circle cx="12" cy="12" r="10" fill="#2E9E44" stroke="#22803A"/>'
          '<path d="M7.5 12.5l3 3 6-6.5" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    "info": '<circle cx="12" cy="12" r="10" fill="#3D72C8" stroke="#24539F"/>'
            '<path d="M12 10.5v7" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="7" r="1.4" fill="#fff"/>',
    "folder": '<path d="M2.5 5.5h6l2 2h10v12h-18z" fill="#E3AE3A" stroke="#B5831A"/>',
}


def pixmap(name: str, size: int = 16) -> QPixmap:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{_SVG[name]}</svg>'
    r = QSvgRenderer(QByteArray(svg.encode()))
    ratio = 2
    pm = QPixmap(size * ratio, size * ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, size * ratio, size * ratio))
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def icon(name: str, size: int = 16) -> QIcon:
    ic = QIcon()
    for s in (size, size * 2):
        ic.addPixmap(pixmap(name, s))
    return ic
