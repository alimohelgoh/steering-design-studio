"""Inputs view: group list on the left, parameter forms on the right."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QStackedWidget, QVBoxLayout, QWidget)

from ..config.schema import GROUPS, OPTION_FIELDS, get_value
from ..core.model import AnalysisOptions
from . import theme
from .tyre_panel import TyrePanel
from .widgets import InfoBar, ParamField, scroll


def _form(title: str):
    box = QGroupBox(title)
    grid = QGridLayout(box)
    grid.setContentsMargins(8, 6, 8, 4)
    grid.setHorizontalSpacing(8)
    grid.setVerticalSpacing(3)
    grid.setColumnStretch(0, 1)
    return box, grid


class InputsPage(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        self.fields: dict[str, ParamField] = {}
        self.opt_fields: dict[str, ParamField] = {}
        self.page_of: dict[str, int] = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self.nav = QListWidget()
        self.nav.setFixedWidth(176)
        self.nav.setSpacing(0)
        root.addWidget(self.nav)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.banner = InfoBar()
        right.addWidget(self.banner)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        root.addLayout(right, 1)

        for g in GROUPS:
            boxes = []
            for sec_title, flist in g.sections:
                box, grid = _form(sec_title)
                for i, f in enumerate(flist):
                    pf = ParamField(f, grid, 2 * i)
                    pf.edited.connect(self._on_edit)
                    self.fields[f.id] = pf
                    self.page_of[f.id] = self.stack.count()
                boxes.append(box)
            if g.id == "steering":
                box = QGroupBox("Steering-arm angle optimiser")
                bl = QVBoxLayout(box)
                bl.setContentsMargins(8, 6, 8, 4)
                self.chk_opt = QCheckBox("Simulate with the optimised steering-arm angle")
                self.chk_opt.setToolTip("The optimised angle for the target % Ackermann is always reported. "
                                        "Tick to use it in the simulation instead of the value entered above.")
                self.chk_opt.toggled.connect(self._on_edit)
                bl.addWidget(self.chk_opt)
                boxes.append(box)
            if g.id == "manoeuvre":
                box, grid = _form("Both-direction check (sine steer)")
                for i, f in enumerate(OPTION_FIELDS):
                    pf = ParamField(f, grid, 2 * i)
                    pf.edited.connect(self._on_edit)
                    self.opt_fields[f.id] = pf
                    self.page_of[f.id] = self.stack.count()
                boxes.append(box)
            self._add_page(g.title, boxes)
            if g.id == "kingpin":
                self.tyre = TyrePanel()
                self.tyre.changed.connect(self._on_edit)
                self.tyre_page = self.stack.count()
                self._add_page("Tyre", [self.tyre], single=True)
        self.titles = [self.nav.item(i).text() for i in range(self.nav.count())]
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

    def _add_page(self, title, widgets, single=False):
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(2, 0, 6, 6)
        lay.setSpacing(4)
        head = QLabel(title)
        head.setObjectName("PageTitle")
        lay.addWidget(head)
        if single:
            lay.addWidget(widgets[0], 1)
        else:
            grid = QGridLayout()
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(2)
            for k, w in enumerate(widgets):
                grid.addWidget(w, k // 2, k % 2, Qt.AlignTop)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            lay.addLayout(grid)
            lay.addStretch(1)
        self.stack.addWidget(scroll(inner))
        QListWidgetItem(title, self.nav)

    # ---------------------------------------------------------------- data
    def load(self, P: dict, options: AnalysisOptions):
        for pf in self.fields.values():
            pf.set_si(get_value(P, pf.f.key))
        for pf in self.opt_fields.values():
            pf.set_si(getattr(options, pf.f.key[1]))
        self.chk_opt.blockSignals(True)
        self.chk_opt.setChecked(options.do_optimise)
        self.chk_opt.blockSignals(False)
        self.tyre.set_tyres(P["tyreFront"], P["tyreRear"])
        self.clear_errors()
        self.update_active()

    def collect(self):
        texts, choices = {}, {}
        for fid, pf in self.fields.items():
            (choices if pf.f.kind == "choice" else texts)[fid] = pf.text()
        opt = {fid: pf.text() for fid, pf in self.opt_fields.items()}
        return texts, choices, self.tyre.collect(), opt, self.chk_opt.isChecked()

    def restore(self, state):
        """Put back a state produced by collect() without emitting a change per field."""
        texts, choices, tyres, opt, do = state
        for fid, pf in self.fields.items():
            ed = pf.editor
            ed.blockSignals(True)
            if pf.f.kind == "choice":
                ed.setCurrentIndex(max(ed.findData(choices[fid]), 0))
            else:
                ed.setText(texts[fid])
            ed.blockSignals(False)
            pf.set_error(None)
        for fid, pf in self.opt_fields.items():
            pf.editor.blockSignals(True)
            pf.editor.setText(opt[fid])
            pf.editor.blockSignals(False)
        self.chk_opt.blockSignals(True)
        self.chk_opt.setChecked(do)
        self.chk_opt.blockSignals(False)
        self.tyre.blockSignals(True)
        self.tyre.restore(tyres)
        self.tyre.blockSignals(False)
        self.update_active()
        self.changed.emit()

    def snapshot(self):
        t, c, ty, o, d = self.collect()
        return repr((sorted(t.items()), sorted(c.items()),
                     sorted((k, sorted(v.items()) if isinstance(v, dict) else v) for k, v in ty.items()),
                     sorted(o.items()), d))

    def update_active(self):
        _, choices, *_ = self.collect()
        for pf in self.fields.values():
            if pf.f.active_when is not None:
                pf.set_active(pf.f.active_when(choices))

    def _on_edit(self, *_):
        self.update_active()
        self.changed.emit()

    # -------------------------------------------------------------- errors
    def clear_errors(self):
        for pf in list(self.fields.values()) + list(self.opt_fields.values()):
            pf.set_error(None)
        for i, t in enumerate(self.titles):
            it = self.nav.item(i)
            it.setText(t)
            it.setForeground(QBrush(QColor(theme.INK)))
        self.banner.hide()

    def show_errors(self, vr):
        self.clear_errors()
        counts = {}
        for fid, msg in vr.errors.items():
            pf = self.fields.get(fid) or self.opt_fields.get(fid)
            if pf:
                pf.set_error(msg)
                counts[self.page_of[fid]] = counts.get(self.page_of[fid], 0) + 1
        if vr.tyre_errors:
            self.tyre.show_errors(vr.tyre_errors)
            counts[self.tyre_page] = counts.get(self.tyre_page, 0) + len(vr.tyre_errors)
        for i, n in counts.items():
            it = self.nav.item(i)
            it.setText(f"{self.titles[i]}  ({n})")
            it.setForeground(QBrush(QColor(theme.BAD)))
        n = vr.count()
        msg = f"{n} input{'s' if n != 1 else ''} to correct before the analysis can run."
        if vr.general:
            msg += "<br>" + "<br>".join(vr.general)
        self.banner.show_message("error", msg)
        if counts:
            first = min(counts)
            self.nav.setCurrentRow(first)
            for fid in vr.errors:
                pf = self.fields.get(fid) or self.opt_fields.get(fid)
                if pf and self.page_of[fid] == first:
                    pf.editor.setFocus()
                    self.stack.widget(first).ensureWidgetVisible(pf.editor, 40, 60)
                    break
