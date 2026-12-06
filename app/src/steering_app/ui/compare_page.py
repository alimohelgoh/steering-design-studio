"""Case comparison: keep runs as named cases in the project and compare them."""
from __future__ import annotations

import copy

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..results.summary import KEY_OUTPUTS, key_values, num
from ..visualization import plots as _plots  # noqa: F401  (applies the figure style)
from ..visualization.style import Plot
from .widgets import InfoBar
from .worker import BatchWorker

DEG = "°"
OVERLAYS = [
    ("tsw", "Steering-wheel torque against time", "Time (s)", "Steering-wheel torque (N·m)",
     lambda r: (r.R["t"], r.R["S"]["Tsw"])),
    ("rack", "Total rack force against time", "Time (s)", "Rack force (N)",
     lambda r: (r.R["t"], r.R["S"]["Frack"])),
    ("io", "Inner against outer road-wheel angle", f"Outer road-wheel angle ({DEG})",
     f"Inner road-wheel angle ({DEG})", lambda r: (r.A["outer_deg"], r.A["inner_deg"])),
    ("ack", "Ackermann over the steering range", f"Outer road-wheel angle ({DEG})", "Ackermann (%)",
     lambda r: (r.A["outer_deg"], r.A["pctAck"])),
    ("ay", "Lateral acceleration against time", "Time (s)", "Lateral acceleration (m/s²)",
     lambda r: (r.R["t"], r.R["ay"])),
]


class ComparePage(QWidget):
    """Cases are {'name', 'params', 'options', 'values', 'timestamp'}; full results are kept
    in memory only and can be recalculated from the stored inputs."""
    changed = Signal()
    busy = Signal(bool)
    status = Signal(str, str)

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("Page")
        self.settings = settings
        self.watermark = ""
        self.cases = []
        self.results = {}                 # case index -> AnalysisResult
        self.worker = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.info = InfoBar()
        lay.addWidget(self.info)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        hl = QLabel("Cases")
        hl.setStyleSheet("font-weight: 600;")
        ll.addWidget(hl)
        self.list = QListWidget()
        self.list.setMinimumWidth(220)
        self.list.itemChanged.connect(self._toggled)
        ll.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.ren = QPushButton("Rename")
        self.ren.clicked.connect(self._rename)
        self.dele = QPushButton("Delete")
        self.dele.clicked.connect(self._delete)
        row.addWidget(self.ren)
        row.addWidget(self.dele)
        ll.addLayout(row)
        self.recalc = QPushButton("Recalculate cases")
        self.recalc.setToolTip("Rebuild the curves of cases loaded from the project file")
        self.recalc.clicked.connect(self._recalc)
        ll.addWidget(self.recalc)
        split.addWidget(left)

        mid = QSplitter(Qt.Vertical)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(22)
        mid.addWidget(self.table)
        panel = QFrame()
        panel.setObjectName("PlotPanel")
        panel.setStyleSheet("QFrame#PlotPanel { background: white; border: 1px solid #D4D4D4; }")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(8, 6, 8, 6)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Overlay"))
        self.ov = QComboBox()
        for k, t, *_ in OVERLAYS:
            self.ov.addItem(t, k)
        self.ov.currentIndexChanged.connect(self._plot)
        r2.addWidget(self.ov, 1)
        pl.addLayout(r2)
        self.fig = Figure(figsize=(6, 4), dpi=100, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.fig)
        pl.addWidget(self.canvas, 1)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet("color: #1A1A1A; padding: 2px 6px;")
        pl.addWidget(self.caption)
        mid.addWidget(panel)
        mid.setSizes([300, 420])
        split.addWidget(mid)
        split.setSizes([240, 900])
        lay.addWidget(split, 1)
        self.empty_hint()

    # ----------------------------------------------------------- data
    def empty_hint(self):
        if not self.cases:
            self.info.show_message("info", "Run the analysis, then use Add case in the ribbon to keep the "
                                   "result. Cases are saved with the project.")
        else:
            self.info.hide()

    def set_cases(self, cases):
        self.cases = [dict(c) for c in cases]
        for c in self.cases:
            c.setdefault("show", True)
        self.results = {}
        self._rebuild()

    def to_json(self):
        return [{k: c[k] for k in ("name", "params", "options", "values", "timestamp", "show") if k in c}
                for c in self.cases]

    def add_case(self, res, params, options):
        n = len(self.cases) + 1
        name, ok = QInputDialog.getText(self, "Add case", "Case name:", text=f"Case {n}")
        if not ok:
            return False
        name = name.strip() or f"Case {n}"
        self.cases.append({"name": name, "params": copy.deepcopy(params),
                           "options": dict(do_optimise=options.do_optimise, sine_amp_deg=options.sine_amp_deg,
                                           sine_freq=options.sine_freq, sine_tEnd=options.sine_tEnd),
                           "values": key_values(res), "timestamp": res.timestamp, "show": True})
        self.results[len(self.cases) - 1] = res
        self._rebuild()
        self.changed.emit()
        self.status.emit("ok", f"Stored the current results as “{name}”.")
        return True

    def _rebuild(self):
        self.list.blockSignals(True)
        self.list.clear()
        for c in self.cases:
            it = QListWidgetItem(c["name"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if c.get("show", True) else Qt.Unchecked)
            it.setToolTip(f"Calculated {c.get('timestamp', '')}")
            self.list.addItem(it)
        self.list.blockSignals(False)
        has = bool(self.cases)
        for b in (self.ren, self.dele):
            b.setEnabled(has)
        self.recalc.setEnabled(any(i not in self.results for i in range(len(self.cases))))
        self.empty_hint()
        self._fill()
        self._plot()

    def _toggled(self, it):
        i = self.list.row(it)
        self.cases[i]["show"] = it.checkState() == Qt.Checked
        self._fill()
        self._plot()
        self.changed.emit()

    def _rename(self):
        i = self.list.currentRow()
        if i < 0:
            return
        name, ok = QInputDialog.getText(self, "Rename case", "Case name:", text=self.cases[i]["name"])
        if ok and name.strip():
            self.cases[i]["name"] = name.strip()
            self._rebuild()
            self.changed.emit()

    def _delete(self):
        i = self.list.currentRow()
        if i < 0:
            return
        del self.cases[i]
        self.results = {(k if k < i else k - 1): v for k, v in self.results.items() if k != i}
        self._rebuild()
        self.changed.emit()

    def _recalc(self):
        from ..core.model import AnalysisOptions
        todo = [i for i in range(len(self.cases)) if i not in self.results]
        if not todo or self.worker is not None:
            return
        jobs = [(copy.deepcopy(self.cases[i]["params"]), AnalysisOptions(**self.cases[i]["options"])) for i in todo]
        self._todo = todo
        self.worker = BatchWorker(jobs, self)
        self.worker.progress.connect(lambda i, n: self.status.emit("busy", f"Recalculating case {i} of {n}"))
        self.worker.item.connect(self._item)
        self.worker.done.connect(self._done)
        self.recalc.setEnabled(False)
        self.busy.emit(True)
        self.worker.start()

    def _item(self, j, res, err):
        i = self._todo[j]
        if res is not None:
            self.results[i] = res
            self.cases[i]["values"] = key_values(res)
        else:
            self.status.emit("error", f"{self.cases[i]['name']}: {err}")

    def _done(self, cancelled):
        self.worker.deleteLater()
        self.worker = None
        self.busy.emit(False)
        self._rebuild()
        self.status.emit("ok", "Cases recalculated.")

    # ---------------------------------------------------------- views
    def _shown(self):
        return [i for i, c in enumerate(self.cases) if c.get("show", True)]

    def _fill(self):
        idx = self._shown()
        cols = [self.cases[i]["name"] for i in idx]
        if len(idx) > 1:
            cols += [f"{self.cases[i]['name']} vs {self.cases[idx[0]]['name']}" for i in idx[1:]]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        rows = [(n + (f" ({u})" if u else ""), k, fmt) for k, n, u, _, fmt in KEY_OUTPUTS] + [("Verdict", "pass", "")]
        self.table.setRowCount(len(rows))
        self.table.setVerticalHeaderLabels([r[0] for r in rows])
        base = self.cases[idx[0]]["values"] if idx else None
        for r, (_, k, fmt) in enumerate(rows):
            for c, i in enumerate(idx):
                v = self.cases[i]["values"].get(k)
                txt = ("Pass" if v else "Fail") if k == "pass" else num(v, fmt)
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, it)
            for c, i in enumerate(idx[1:], len(idx)):
                if k == "pass":
                    self.table.setItem(r, c, QTableWidgetItem(""))
                    continue
                v, b = self.cases[i]["values"][k], base[k]
                txt = "" if b == 0 else f"{'+' if v >= b else ''}{num(100 * (v - b) / abs(b), '.1f')} %"
                it = QTableWidgetItem(txt.replace("+-", "−"))
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                it.setForeground(Qt.darkGray)
                self.table.setItem(r, c, it)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

    def _plot(self, *_):
        self.fig.clear()
        idx = [i for i in self._shown() if i in self.results]
        k = self.ov.currentData()
        _, title, xl, yl, get = next(o for o in OVERLAYS if o[0] == k)
        if not idx:
            self.canvas.draw_idle()
            missing = len(self._shown())
            self.caption.setText("Recalculate the cases to draw their curves." if missing else "")
            return
        p = Plot(self.fig, self.settings.plot_style(self.watermark))
        for j, i in enumerate(idx):
            x, y = get(self.results[i])
            p.line(np.asarray(x), np.asarray(y), self.cases[i]["name"] if len(idx) > 1 else None,
                   idx=j, name=self.cases[i]["name"], label_at="end" if k in ("io", "ack") else None)
        p.finish(xl, yl, equal=False)
        self.canvas.draw_idle()
        names = ", ".join(self.cases[i]["name"] for i in idx)
        self.caption.setText(f"<b>{title}.</b> Cases shown: {names}.")

    def is_running(self):
        return self.worker is not None
