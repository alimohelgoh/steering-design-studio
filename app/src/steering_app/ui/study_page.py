"""Parameter study: vary one input over a range and follow the key results."""
from __future__ import annotations

import copy
import csv
import os
from decimal import Decimal

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..config.schema import all_fields, check_rule, format_display, get_value, parse_number, set_value
from ..results.summary import KEY_OUTPUTS, key_values, num
from ..visualization import plots as _plots  # noqa: F401  (applies the figure style)
from ..visualization.style import Plot
from . import theme
from .widgets import InfoBar
from .worker import BatchWorker


def _wu(value: str, unit: str) -> str:
    """Value with unit: no space before the degree sign."""
    if not unit:
        return value
    return value + unit if unit == "\u00b0" else f"{value} {unit}"


class StudyPage(QWidget):
    busy = Signal(bool)
    status = Signal(str, str)          # kind, text

    def __init__(self, settings, get_base):
        super().__init__()
        self.setObjectName("Page")
        self.settings = settings
        self.get_base = get_base           # () -> (params, options) or None
        self.watermark = ""
        self.worker = None
        self.points = []                   # [(x_display, res|None, err)]
        self.fields = [f for f in all_fields() if f.kind == "float"]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.info = InfoBar()
        lay.addWidget(self.info)

        ctl = QFrame()
        ctl.setObjectName("StudyBar")
        ctl.setStyleSheet("QFrame#StudyBar { background: white; border: 1px solid #D4D4D4; }")
        g = QGridLayout(ctl)
        g.setContentsMargins(10, 8, 10, 8)
        g.setHorizontalSpacing(8)
        g.addWidget(QLabel("Vary"), 0, 0)
        self.param = QComboBox()
        self.param.setMinimumWidth(300)
        for f in self.fields:
            self.param.addItem(f"{f.label} ({f.unit.label})" if f.unit.label else f.label, f.id)
        self.param.currentIndexChanged.connect(self._param_changed)
        g.addWidget(self.param, 0, 1)
        g.addWidget(QLabel("from"), 0, 2)
        self.lo = QLineEdit()
        self.lo.setFixedWidth(80)
        self.lo.setAlignment(Qt.AlignRight)
        g.addWidget(self.lo, 0, 3)
        g.addWidget(QLabel("to"), 0, 4)
        self.hi = QLineEdit()
        self.hi.setFixedWidth(80)
        self.hi.setAlignment(Qt.AlignRight)
        g.addWidget(self.hi, 0, 5)
        self.unit = QLabel()
        self.unit.setObjectName("FieldUnit")
        g.addWidget(self.unit, 0, 6)
        g.addWidget(QLabel("in"), 0, 7)
        self.steps = QSpinBox()
        self.steps.setRange(2, 41)
        self.steps.setValue(7)
        self.steps.setSuffix(" steps")
        g.addWidget(self.steps, 0, 8)
        self.run_b = QPushButton("Run study")
        self.run_b.setObjectName("Primary")
        self.run_b.clicked.connect(self.run)
        g.addWidget(self.run_b, 0, 9)
        self.cancel_b = QPushButton("Cancel")
        self.cancel_b.setEnabled(False)
        self.cancel_b.clicked.connect(self.cancel)
        g.addWidget(self.cancel_b, 0, 10)
        self.prog = QProgressBar()
        self.prog.setFixedWidth(160)
        self.prog.setFormat("Run %v of %m")
        self.prog.hide()
        g.addWidget(self.prog, 0, 11)
        g.setColumnStretch(12, 1)
        lay.addWidget(ctl)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        left = QFrame()
        left.setObjectName("PlotPanel")
        left.setStyleSheet("QFrame#PlotPanel { background: white; border: 1px solid #D4D4D4; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(8, 6, 8, 6)
        row = QHBoxLayout()
        row.addWidget(QLabel("Show"))
        self.out = QComboBox()
        for k, name, unit, _, _ in KEY_OUTPUTS:
            self.out.addItem(f"{name} ({unit})" if unit else name, k)
        self.out.currentIndexChanged.connect(self._plot)
        row.addWidget(self.out, 1)
        ll.addLayout(row)
        self.fig = Figure(figsize=(5, 4.5), dpi=100, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.fig)
        ll.addWidget(self.canvas, 1)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet("color: #1A1A1A; padding: 2px 6px;")
        ll.addWidget(self.caption)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(22)
        rl.addWidget(self.table, 1)
        br = QHBoxLayout()
        br.addStretch(1)
        self.csv_b = QPushButton("Export table (CSV)...")
        self.csv_b.setEnabled(False)
        self.csv_b.clicked.connect(self.export_csv)
        br.addWidget(self.csv_b)
        rl.addLayout(br)
        split.addWidget(right)
        split.setSizes([520, 700])
        lay.addWidget(split, 1)
        self._param_changed()

    # ------------------------------------------------------------ setup
    def _field(self):
        fid = self.param.currentData()
        return next(f for f in self.fields if f.id == fid)

    def _param_changed(self, *_):
        f = self._field()
        self.unit.setText(f.unit.label)
        base = self.get_base()
        if base is None:
            return
        v = f.unit.from_si(get_value(base[0], f.key))
        lo, hi = (v * 0.8, v * 1.2) if v else (-1.0, 1.0)
        if lo > hi:
            lo, hi = hi, lo
        self.lo.setText(format_display(float(f"{lo:.4g}")))
        self.hi.setText(format_display(float(f"{hi:.4g}")))

    def refresh_base(self):
        if not self.lo.text():
            self._param_changed()

    # -------------------------------------------------------------- run
    def run(self):
        if self.worker is not None:
            return
        base = self.get_base()
        if base is None:
            self.info.show_message("error", "Correct the inputs on the Inputs tab first. The study starts "
                                   "from the current inputs.")
            return
        f = self._field()
        try:
            lo, hi = parse_number(self.lo.text()), parse_number(self.hi.text())
        except ValueError:
            self.info.show_message("error", "Enter numbers for the start and end of the range.")
            return
        if lo == hi:
            self.info.show_message("error", "The start and end of the range must differ.")
            return
        n = self.steps.value()
        xs = [float(Decimal(repr(lo)) + (Decimal(repr(hi)) - Decimal(repr(lo))) * i / (n - 1)) for i in range(n)]
        jobs, bad = [], []
        P0, opt = base
        for x in xs:
            si = f.unit.to_si(repr(x))
            msg = check_rule(f.rule, si)
            if msg:
                bad.append(f"{num(x, 'g')}: {msg}")
            P = copy.deepcopy(P0)
            set_value(P, f.key, si)
            jobs.append((P, opt))
        if bad:
            self.info.show_message("error", "Part of the range is not allowed. " + bad[0])
            return
        self.info.hide()
        self.xs = xs
        self.study_field = f
        self.points = [(x, None, "not run") for x in xs]
        self.worker = BatchWorker(jobs, self)
        self.worker.progress.connect(self._progress)
        self.worker.item.connect(self._item)
        self.worker.done.connect(self._done)
        self.prog.setRange(0, n)
        self.prog.setValue(0)
        self.prog.show()
        self.run_b.setEnabled(False)
        self.cancel_b.setEnabled(True)
        self.busy.emit(True)
        self.worker.start()

    def cancel(self):
        if self.worker is not None:
            self.worker.request_cancel()
            self.cancel_b.setEnabled(False)

    def _progress(self, i, n):
        self.prog.setValue(i)
        self.status.emit("busy", f"Parameter study: run {i} of {n}")

    def _item(self, i, res, err):
        x = self.points[i][0]
        self.points[i] = (x, key_values(res) if res is not None else None, err)
        self._fill()
        self._plot()

    def _done(self, cancelled):
        self.worker.deleteLater()
        self.worker = None
        self.prog.hide()
        self.run_b.setEnabled(True)
        self.cancel_b.setEnabled(False)
        self.busy.emit(False)
        ok = sum(1 for _, v, _ in self.points if v is not None)
        failed = sum(1 for _, v, e in self.points if v is None and e != "not run")
        txt = f"Parameter study finished: {ok} of {len(self.points)} runs completed"
        if failed:
            txt += f", {failed} failed (see table)"
        if cancelled:
            txt = f"Parameter study cancelled after {ok} runs"
        self.status.emit("warn" if (failed or cancelled) else "ok", txt + ".")
        self.csv_b.setEnabled(ok > 0)

    # ------------------------------------------------------------ views
    def _fill(self):
        f = self.study_field
        heads = [f"{f.label} ({f.unit.label})" if f.unit.label else f.label]
        heads += [f"{n} ({u})" if u else n for _, n, u, _, _ in KEY_OUTPUTS] + ["Verdict"]
        self.table.setColumnCount(len(heads))
        self.table.setHorizontalHeaderLabels(heads)
        self.table.setRowCount(len(self.points))
        for r, (x, vals, err) in enumerate(self.points):
            it = QTableWidgetItem(num(x, ".4g"))
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r, 0, it)
            for c, (k, _, _, _, fmt) in enumerate(KEY_OUTPUTS, 1):
                txt = num(vals[k], fmt) if vals else ""
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, it)
            if vals:
                it = QTableWidgetItem("Pass" if vals["pass"] else "Fail")
                it.setForeground(Qt.darkGreen if vals["pass"] else Qt.red)
            else:
                it = QTableWidgetItem("" if err == "not run" else "Failed")
                it.setToolTip(err)
            self.table.setItem(r, len(heads) - 1, it)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)

    def _plot(self, *_):
        self.fig.clear()
        pts = [(x, v) for x, v, _ in self.points if v is not None]
        if len(pts) < 1:
            self.canvas.draw_idle()
            self.caption.setText("")
            return
        k = self.out.currentData()
        name, unit = next((n, u) for kk, n, u, _, _ in KEY_OUTPUTS if kk == k)
        f = self.study_field
        p = Plot(self.fig, self.settings.plot_style(self.watermark))
        x = np.array([a for a, _ in pts])
        y = np.array([b[k] for _, b in pts])
        p.line(x, y, None, idx=0, name=name)
        p.ax.plot(x, y, "o", ms=4, mfc="white", mec=theme.INK if p.style.mode != "colour" else "#1F5FBF",
                  mew=1.2, zorder=4)
        p.finish(f"{f.label} ({f.unit.label})" if f.unit.label else f.label,
                 f"{name} ({unit})" if unit else name)
        self.canvas.draw_idle()
        i_min, i_max = int(np.argmin(y)), int(np.argmax(y))
        self.caption.setText(
            f"<b>{name}</b> against {f.label.lower()}. It ranges from {num(y[i_min], '.3g')} "
            f"at {_wu(num(x[i_min], '.4g'), f.unit.label)} to {num(y[i_max], '.3g')} "
            f"at {_wu(num(x[i_max], '.4g'), f.unit.label)}.")

    def export_csv(self):
        f = self.study_field
        start = os.path.join(self.settings.export_dir(), f"study_{f.key[-1]}.csv")
        p, _ = QFileDialog.getSaveFileName(self, "Export study", start, "CSV (*.csv)")
        if not p:
            return
        try:
            with open(p, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow([f"{f.label} ({f.unit.label})"] + [f"{n} ({u})" if u else n for _, n, u, _, _ in KEY_OUTPUTS]
                           + ["Verdict", "Error"])
                for x, vals, err in self.points:
                    if vals:
                        w.writerow([repr(x)] + [repr(vals[k]) for k, *_ in KEY_OUTPUTS]
                                   + ["Pass" if vals["pass"] else "Fail", ""])
                    else:
                        w.writerow([repr(x)] + [""] * len(KEY_OUTPUTS) + ["", err])
        except OSError as e:
            self.status.emit("error", f"The study could not be saved: {e}")
            return
        self.settings.set("export_dir", os.path.dirname(p))
        self.status.emit("ok", f"Study saved: {p}")

    def is_running(self):
        return self.worker is not None
