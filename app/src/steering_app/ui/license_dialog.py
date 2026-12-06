"""Activation dialog shown when no valid licence is installed, and from File > License."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

from .. import APP_NAME
from ..licensing import core as lic_core
from . import theme
from .widgets import InfoBar


class ActivationDialog(QDialog):
    """Paste a licence key or load a .sdslic file. Nothing is sent over the network."""

    def __init__(self, problem: str = "", parent=None, startup: bool = True):
        super().__init__(parent)
        self.setWindowTitle(f"Activate {APP_NAME}")
        self.setModal(True)
        self.setMinimumWidth(600)
        self.licence = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)

        head = QLabel("Activate this copy")
        f = head.font()
        f.setPointSizeF(f.pointSizeF() + 4)
        f.setWeight(QFont.DemiBold)
        head.setFont(f)
        lay.addWidget(head)
        intro = QLabel("Enter the licence key you received, or open the licence file (.sdslic). "
                       "Activation works offline.")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.info = InfoBar()
        lay.addWidget(self.info)
        if problem:
            self.info.show_message("warn", problem)

        box = QFrame()
        box.setObjectName("MachineBox")
        box.setStyleSheet("QFrame#MachineBox { background: #F4F5F7; border: 1px solid #D4D4D4; }")
        bl = QHBoxLayout(box)
        bl.setContentsMargins(10, 8, 10, 8)
        bl.addWidget(QLabel("Computer ID"))
        self.mid = QLineEdit(lic_core.machine_id())
        self.mid.setReadOnly(True)
        mf = QFont("Consolas")
        mf.setStyleHint(QFont.Monospace)
        self.mid.setFont(mf)
        self.mid.setMinimumWidth(220)
        bl.addWidget(self.mid, 1)
        cp = QPushButton("Copy")
        cp.clicked.connect(lambda: (QGuiApplication.clipboard().setText(self.mid.text()),
                                    self.info.show_message("info", "Computer ID copied. Send it to your "
                                                           "supplier to receive a key for this computer.")))
        bl.addWidget(cp)
        lay.addWidget(box)

        lay.addWidget(QLabel("Licence key"))
        self.key = QPlainTextEdit()
        self.key.setPlaceholderText("SDS1....")
        self.key.setFont(mf)
        self.key.setFixedHeight(96)
        lay.addWidget(self.key)

        row = QHBoxLayout()
        load = QPushButton("Open licence file...")
        load.clicked.connect(self._load)
        row.addWidget(load)
        row.addStretch(1)
        self.cancel = QPushButton("Exit" if startup else "Cancel")
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.cancel)
        self.ok = QPushButton("Activate")
        self.ok.setObjectName("Primary")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._activate)
        row.addWidget(self.ok)
        lay.addLayout(row)

    def _load(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open licence file", "",
                                           "Licence file (*.sdslic);;All files (*)")
        if not p:
            return
        try:
            with open(p, encoding="ascii", errors="replace") as fh:
                self.key.setPlainText(fh.read())
        except OSError as e:
            self.info.show_message("error", f"The file could not be read: {e}")
            return
        self._activate()

    def _activate(self):
        text = self.key.toPlainText().strip()
        if not text:
            self.info.show_message("error", "Paste a licence key or open a licence file.")
            return
        try:
            self.licence = lic_core.install(text)
        except lic_core.LicenseError as e:
            self.info.show_message("error", str(e))
            return
        except OSError as e:
            self.info.show_message("error", f"The licence could not be saved: {e}")
            return
        self.accept()


def edition_colour(lic) -> str:
    return {"Professional": theme.OK, "Academic": theme.ACCENT, "Trial": theme.WARN}.get(lic.edition, theme.MUTED)
