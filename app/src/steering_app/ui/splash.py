"""Intro screen shown while the application loads."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QSplashScreen

from .. import __version__


class IntroSplash(QSplashScreen):
    def __init__(self, image_path: str):
        pm = QPixmap(image_path)
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry().width() if screen else 1400
        width = min(860, int(avail * 0.6))
        pm = pm.scaledToWidth(width, Qt.SmoothTransformation)
        super().__init__(pm, Qt.WindowStaysOnTopHint)
        self._msg = "Loading"

    def set_status(self, text: str):
        self._msg = text
        self.showMessage(text)          # triggers a repaint via drawContents

    def drawContents(self, p: QPainter):
        r = self.rect()
        band = QRect(0, r.height() - 28, r.width(), 28)
        p.fillRect(band, QColor(0, 0, 0, 165))
        f = QFont("Segoe UI")
        f.setPointSizeF(9)
        p.setFont(f)
        p.setPen(QColor(235, 235, 235))
        p.drawText(band.adjusted(12, 0, -12, 0), Qt.AlignVCenter | Qt.AlignLeft, self._msg)
        p.drawText(band.adjusted(12, 0, -12, 0), Qt.AlignVCenter | Qt.AlignRight, f"Version {__version__}")
