"""Tyre input panel: .tir import and editable Magic Formula coefficient table."""
from __future__ import annotations

import re

import os

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..config.schema import format_display, parse_number
from ..core.params import TYRE_COEFFS, tyre_default
from ..core.tyre import read_tir
from . import theme
from .widgets import RichTextDelegate
from .widgets import InfoBar

DESCR = {
    "FNOMIN": "Nominal vertical load F_z0 [N]", "UNLOADED_RADIUS": "Unloaded radius R_0 [m]",
    "PCY1": "Shape factor C_y", "PDY1": "Lateral friction μ_y at F_z0", "PDY2": "Variation of μ_y with load",
    "PDY3": "Variation of μ_y with camber²", "PEY1": "Curvature E_y at F_z0", "PEY2": "Variation of E_y with load",
    "PEY3": "Asymmetry of E_y", "PEY4": "E_y asymmetry with camber",
    "PKY1": "Max cornering stiffness K_y / F_z0", "PKY2": "Load at max K_y / F_z0", "PKY3": "K_y variation with camber",
    "PHY1": "Horizontal shift S_Hy at F_z0", "PHY2": "S_Hy variation with load", "PHY3": "S_Hy variation with camber",
    "PVY1": "Vertical shift S_Vy / F_z at F_z0", "PVY2": "S_Vy variation with load",
    "PVY3": "S_Vy variation with camber", "PVY4": "S_Vy camber variation with load",
    "QBZ1": "Trail slope factor B_t at F_z0", "QBZ2": "B_t variation with load", "QBZ3": "B_t variation with load²",
    "QBZ4": "B_t variation with camber", "QBZ5": "B_t variation with |camber|", "QBZ9": "Residual torque factor B_r",
    "QBZ10": "B_r from B_y·C_y", "QCZ1": "Trail shape factor C_t", "QDZ1": "Peak trail D_t / R_0",
    "QDZ2": "D_t variation with load", "QDZ3": "D_t variation with camber", "QDZ4": "D_t variation with camber²",
    "QDZ6": "Residual peak D_r / R_0", "QDZ7": "D_r variation with load", "QDZ8": "D_r variation with camber",
    "QDZ9": "D_r camber variation with load", "QEZ1": "Trail curvature E_t", "QEZ2": "E_t variation with load",
    "QEZ3": "E_t variation with load²", "QEZ4": "E_t variation with sign(α_t)", "QEZ5": "E_t camber asymmetry",
    "QHZ1": "Trail shift S_Ht", "QHZ2": "S_Ht variation with load", "QHZ3": "S_Ht variation with camber",
    "QHZ4": "S_Ht camber variation with load",
    "LFZO": "Scale: nominal load", "LCY": "Scale: C_y", "LMUY": "Scale: μ_y", "LEY": "Scale: E_y",
    "LKY": "Scale: K_y", "LHY": "Scale: S_Hy", "LVY": "Scale: S_Vy", "LGAY": "Scale: camber (force)",
    "LTR": "Scale: pneumatic trail", "LRES": "Scale: residual torque", "LGAZ": "Scale: camber (torque)",
}


def _html(text: str) -> str:
    """'F_z0 [N]' becomes '<i>F</i><sub>z0</sub> (N)'."""
    text = text.replace("&", "&amp;").replace("<", "&lt;")
    text = re.sub(r"\[([^\]]+)\]", r"(\1)", text)
    text = re.sub(r"([A-Za-z\u03b1-\u03c9])_([A-Za-z0-9]+)", r"<i>\1</i><sub>\2</sub>", text)
    return text


DESCR = {k: _html(v) for k, v in DESCR.items()}


class TyrePanel(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.meta = {"front": {}, "rear": {}}
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        src = QGroupBox("Tyre data (Magic Formula 5.2, pure side slip)")
        src.setToolTip("The default tyre's aligning-torque coefficients are fitted to measured data. "
                       "Load a measured .tir file for design work.")
        sl = QVBoxLayout(src)
        sl.setContentsMargins(8, 6, 8, 6)
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)
        self.name = {}
        self.btn_load = {}
        self.btn_def = {}
        for i, axle in enumerate(("front", "rear")):
            g.addWidget(QLabel(f"{axle.capitalize()} tyre"), i, 0)
            self.name[axle] = QLabel()
            self.name[axle].setObjectName("Muted")
            self.name[axle].setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(self.name[axle], i, 1)
            b = QPushButton("Load .tir file…")
            b.clicked.connect(lambda _=False, a=axle: self.load_tir(a))
            d = QPushButton("Restore default")
            d.clicked.connect(lambda _=False, a=axle: self.restore_default(a))
            self.btn_load[axle], self.btn_def[axle] = b, d
            g.addWidget(b, i, 2)
            g.addWidget(d, i, 3)
        g.setColumnStretch(1, 1)
        sl.addLayout(g)
        self.same = QCheckBox("Same tyre on the rear axle")
        self.same.setChecked(True)
        self.same.toggled.connect(self._same_toggled)
        sl.addWidget(self.same)
        self.banner = InfoBar()
        sl.addWidget(self.banner)
        lay.addWidget(src)

        tab = QGroupBox("Coefficients")
        tab.setToolTip("Double-click a value to edit it.")
        tl = QVBoxLayout(tab)
        tl.setContentsMargins(6, 6, 6, 6)
        self.table = QTableWidget(len(TYRE_COEFFS), 4)
        self.table.setHorizontalHeaderLabels(["Coefficient", "Meaning", "Front", "Rear"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
                                   | QAbstractItemView.AnyKeyPressed)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        hh.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 130)
        self.table.setColumnWidth(3, 130)
        for r, c in enumerate(TYRE_COEFFS):
            it = QTableWidgetItem(c)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(r, 0, it)
            it = QTableWidgetItem(DESCR.get(c, ""))
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(r, 1, it)
            for col in (2, 3):
                v = QTableWidgetItem()
                v.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, col, v)
        self.table.setItemDelegateForColumn(1, RichTextDelegate(self.table, theme.MUTED))
        self.table.setMinimumHeight(420)
        self.table.verticalHeader().setDefaultSectionSize(22)
        self.table.itemChanged.connect(self._item_changed)
        tl.addWidget(self.table)
        lay.addWidget(tab, 1)

    # ----------------------------------------------------------------- state
    def set_tyres(self, front: dict, rear: dict):
        self._loading = True
        same = all(front.get(c) == rear.get(c) for c in TYRE_COEFFS) and \
            front.get("ISO_W_SIGN") == rear.get("ISO_W_SIGN")
        for axle, T, col in (("front", front, 2), ("rear", rear, 3)):
            self.meta[axle] = {"name": T.get("name", ""), "ISO_W_SIGN": bool(T.get("ISO_W_SIGN", False))}
            for r, c in enumerate(TYRE_COEFFS):
                self.table.item(r, col).setText(format_display(float(T[c])))
                self._mark(r, col, None)
        self.same.blockSignals(True)
        self.same.setChecked(same)
        self.same.blockSignals(False)
        self._loading = False
        self._refresh()

    def _refresh(self):
        for axle in ("front", "rear"):
            m = self.meta[axle]
            nm = os.path.basename(m.get("name", "")) or m.get("name", "")
            extra = "  (ISO-W slip sign, converted)" if m.get("ISO_W_SIGN") else ""
            self.name[axle].setText(nm + extra)
        same = self.same.isChecked()
        self.btn_load["rear"].setEnabled(not same)
        self.btn_def["rear"].setEnabled(not same)
        for r in range(len(TYRE_COEFFS)):
            it = self.table.item(r, 3)
            flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
            if not same:
                flags |= Qt.ItemIsEditable
            it.setFlags(flags)
            it.setForeground(QBrush(QColor(theme.MUTED if same else theme.INK)))

    def _same_toggled(self, on):
        if on:
            self._copy_front_to_rear()
        self._refresh()
        self.changed.emit()

    def _copy_front_to_rear(self):
        self._loading = True
        for r in range(len(TYRE_COEFFS)):
            self.table.item(r, 3).setText(self.table.item(r, 2).text())
            self._mark(r, 3, None)
        self.meta["rear"] = dict(self.meta["front"])
        self._loading = False

    def _item_changed(self, it):
        if self._loading or it.column() not in (2, 3):
            return
        try:
            parse_number(it.text())
            self._mark(it.row(), it.column(), None)
        except ValueError:
            self._mark(it.row(), it.column(), "Enter a number.")
        if it.column() == 2 and self.same.isChecked():
            self._loading = True
            self.table.item(it.row(), 3).setText(it.text())
            self._loading = False
        self.changed.emit()

    def _mark(self, row, col, msg):
        it = self.table.item(row, col)
        it.setBackground(QBrush(QColor("#FDECEA")) if msg else QBrush())
        it.setToolTip(msg or "")

    def restore(self, data: dict):
        """Put back a state produced by collect() (undo and redo)."""
        self._loading = True
        for axle, col in (("front", 2), ("rear", 3)):
            self.meta[axle] = dict(data[f"{axle}_meta"])
            for r, c in enumerate(TYRE_COEFFS):
                self.table.item(r, col).setText(data[axle][c])
                self._mark(r, col, None)
        self.same.blockSignals(True)
        self.same.setChecked(bool(data.get("same", False)))
        self.same.blockSignals(False)
        self._loading = False
        self._refresh()

    def collect(self) -> dict:
        out = {"front_meta": dict(self.meta["front"]), "rear_meta": dict(self.meta["rear"]),
               "same": self.same.isChecked()}
        for axle, col in (("front", 2), ("rear", 3)):
            out[axle] = {c: self.table.item(r, col).text() for r, c in enumerate(TYRE_COEFFS)}
        if self.same.isChecked():
            out["rear"] = dict(out["front"])
            out["rear_meta"] = dict(out["front_meta"])
        return out

    def show_errors(self, errs: dict):
        for (axle, c), msg in errs.items():
            r = TYRE_COEFFS.index(c)
            self._mark(r, 2 if axle == "front" else 3, msg)
        if errs:
            first = next(iter(errs))
            self.table.scrollToItem(self.table.item(TYRE_COEFFS.index(first[1]), 0))

    # --------------------------------------------------------------- actions
    def load_tir(self, axle):
        st = QSettings()
        start = st.value("dirs/tir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, f"Load {axle} tyre", start,
                                              "Pacejka tyre files (*.tir);;All files (*)")
        if not path:
            return
        st.setValue("dirs/tir", os.path.dirname(path))
        try:
            T = read_tir(path, tyre_default())
        except OSError as e:
            self.banner.show_message("error", f"The file could not be read: {e}")
            return
        col = 2 if axle == "front" else 3
        self._loading = True
        for r, c in enumerate(TYRE_COEFFS):
            self.table.item(r, col).setText(format_display(float(T[c])))
            self._mark(r, col, None)
        self.meta[axle] = {"name": path, "ISO_W_SIGN": T["ISO_W_SIGN"]}
        self._loading = False
        if axle == "front" and self.same.isChecked():
            self._copy_front_to_rear()
        self._refresh()
        note = " ISO-W slip sign detected and converted." if T["ISO_W_SIGN"] else ""
        self.banner.show_message("info", f"Loaded {os.path.basename(path)} for the {axle} tyre. "
                                 f"Coefficients not in the file keep their default values.{note}")
        self.changed.emit()

    def restore_default(self, axle):
        T = tyre_default()
        col = 2 if axle == "front" else 3
        self._loading = True
        for r, c in enumerate(TYRE_COEFFS):
            self.table.item(r, col).setText(format_display(float(T[c])))
            self._mark(r, col, None)
        self.meta[axle] = {"name": T["name"], "ISO_W_SIGN": False}
        self._loading = False
        if axle == "front" and self.same.isChecked():
            self._copy_front_to_rear()
        self._refresh()
        self.banner.hide()
        self.changed.emit()
