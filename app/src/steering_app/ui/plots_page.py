"""Plots view: plot list, own toolbar (always visible icons), canvas, readout."""
from __future__ import annotations

import math
import os
import re

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QSizePolicy,
                               QSplitter, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from ..visualization.plots import PLOTS, build_figure, figure_number
from .icons import icon
from .widgets import InfoBar


_GREEK = {"theta": "θ", "delta": "δ", "alpha": "α", "beta": "β", "gamma": "γ", "psi": "ψ",
          "omega": "ω", "mu": "μ", "cdot": "·", "circ": "°"}
_MATH = [(re.compile(r"\\math(?:rm|it)\{([^}]*)\}"), r"\1"),
         (re.compile(r"\\([a-zA-Z]+)"), lambda m: _GREEK.get(m.group(1), m.group(1))),
         (re.compile(r"[${}]"), ""), (re.compile(r"[_^]"), "")]


def plain(text: str) -> str:
    """Plain-text version of a Matplotlib mathtext label for the readout."""
    for rx, rep in _MATH:
        text = rx.sub(rep, text)
    return text.strip()


def _num(v: float) -> str:
    return f"{v:.4g}".replace("-", "\u2212")


class PlotsPage(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.setObjectName("Page")
        self.settings = settings
        self.res = None
        self.watermark = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.stale = InfoBar()
        lay.addWidget(self.stale)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setMinimumWidth(210)
        groups = {}
        for spec in PLOTS:
            if spec.group not in groups:
                gi = QTreeWidgetItem([spec.group])
                gi.setFlags(Qt.ItemIsEnabled)
                f = gi.font(0)
                f.setBold(True)
                gi.setFont(0, f)
                self.tree.addTopLevelItem(gi)
                groups[spec.group] = gi
            it = QTreeWidgetItem([spec.title])
            it.setData(0, Qt.UserRole, spec.id)
            it.setToolTip(0, f"Figure {figure_number(spec)}")
            groups[spec.group].addChild(it)
        self.tree.expandAll()
        self.tree.currentItemChanged.connect(self._select)
        split.addWidget(self.tree)

        panel = QFrame()
        panel.setStyleSheet("QFrame#PlotPanel { background: white; border: 1px solid #D4D4D4; }")
        panel.setObjectName("PlotPanel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(6, 4, 6, 4)
        pl.setSpacing(2)

        self.fig = Figure(figsize=(8, 4.8), dpi=100, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.mpl = NavigationToolbar2QT(self.canvas, self)   # functions only, never shown
        self.mpl.hide()

        bar = QHBoxLayout()
        bar.setSpacing(2)
        self.tools = {}
        for key, ic, tip, fn, checkable in (
                ("home", "home", "Reset view", self.mpl.home, False),
                ("back", "back", "Previous view", self.mpl.back, False),
                ("forward", "forward", "Next view", self.mpl.forward, False),
                (None, None, None, None, None),
                ("pan", "pan", "Pan (drag with the left mouse button)", self._pan, True),
                ("zoom", "zoom", "Zoom to rectangle", self._zoom, True),
                (None, None, None, None, None),
                ("save", "save", "Save image...", self.save_image, False),
                ("copy", "copy", "Copy image to clipboard", self.copy_image, False)):
            if key is None:
                sep = QFrame()
                sep.setFrameShape(QFrame.VLine)
                sep.setStyleSheet("color: #DADADA;")
                bar.addWidget(sep)
                continue
            b = QToolButton()
            b.setObjectName("PlotTool")
            b.setIcon(icon(ic, 18))
            b.setIconSize(QSize(18, 18))
            b.setToolTip(tip)
            b.setCheckable(checkable)
            b.clicked.connect(fn)
            bar.addWidget(b)
            self.tools[key] = b
        bar.addStretch(1)
        self.readout_top = None
        pl.addLayout(bar)
        pl.addWidget(self.canvas, 1)
        self.caption = QLabel()
        self.caption.setObjectName("Caption")
        self.caption.setWordWrap(True)
        self.caption.setTextFormat(Qt.RichText)
        self.caption.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.caption.setStyleSheet("QLabel#Caption { color: #1A1A1A; padding: 4px 10px 2px 10px; }")
        pl.addWidget(self.caption)
        self.readout = QLabel(" ")
        self.readout.setObjectName("Readout")
        pl.addWidget(self.readout)
        self.empty = QLabel("No results. Run the analysis (F5).")
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        pl.addWidget(self.empty, 1)
        split.addWidget(panel)
        split.setStretchFactor(1, 1)
        split.setSizes([230, 900])
        lay.addWidget(split, 1)
        self.canvas.mpl_connect("motion_notify_event", self._hover)
        self.vline = None
        self._set_empty(True)

    # ---------------------------------------------------------------- tools
    def _pan(self):
        self.mpl.pan()
        self._sync_modes()

    def _zoom(self):
        self.mpl.zoom()
        self._sync_modes()

    def _sync_modes(self):
        mode = str(self.mpl.mode).lower()
        self.tools["pan"].setChecked("pan" in mode)
        self.tools["zoom"].setChecked("zoom" in mode)

    def _current_spec(self):
        it = self.tree.currentItem()
        pid = it.data(0, Qt.UserRole) if it else None
        return next((s for s in PLOTS if s.id == pid), None)

    def save_image(self):
        spec = self._current_spec()
        if self.res is None or spec is None:
            return
        start = os.path.join(self.settings.export_dir(), f"{spec.id}.png")
        p, _ = QFileDialog.getSaveFileName(self, "Save image", start,
                                           "PNG image (*.png);;SVG image (*.svg);;PDF (*.pdf)")
        if p:
            self.settings.set("export_dir", os.path.dirname(p))
            self.fig.savefig(p, dpi=self.settings.get("export_dpi"), facecolor="white")

    def copy_image(self):
        QApplication.clipboard().setPixmap(self.canvas.grab())

    # ------------------------------------------------------------------ data
    def _set_empty(self, on):
        self.empty.setVisible(on)
        self.canvas.setVisible(not on)
        self.readout.setVisible(not on)
        self.caption.setVisible(not on)
        for b in self.tools.values():
            b.setEnabled(not on)

    def clear(self):
        self.res = None
        self.fig.clear()
        self.canvas.draw_idle()
        self.caption.setText("")
        self.stale.hide()
        self._set_empty(True)

    def show_result(self, res):
        self.res = res
        self._set_empty(False)
        cur = self.tree.currentItem()
        if cur is None or cur.data(0, Qt.UserRole) is None:
            self.tree.setCurrentItem(self.tree.topLevelItem(0).child(0))
        else:
            self._select(cur, None)

    def select_plot(self, pid):
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                if g.child(j).data(0, Qt.UserRole) == pid:
                    self.tree.setCurrentItem(g.child(j))
                    return

    def _select(self, cur, _prev):
        if cur is None or self.res is None or cur.data(0, Qt.UserRole) is None:
            return
        spec = self._current_spec()
        self.redraw()

    def redraw(self):
        spec = self._current_spec()
        if spec is None or self.res is None:
            return
        _, title, message = build_figure(spec, self.res, fig=self.fig,
                                         style=self.settings.plot_style(self.watermark))
        self.vline = None
        self.mpl.update()                    # reset view history for the new plot
        self.canvas.draw_idle()
        self.caption.setText(f"<b>Figure {figure_number(spec)}.</b> {title}. {message}")
        self.readout.setText(" ")

    def _hover(self, ev):
        if self.res is None or ev.inaxes is None or ev.xdata is None:
            return
        ax = ev.inaxes
        xlabel = plain(ax.get_xlabel().split(" (")[0]) or "x"
        parts = [f"{xlabel} {_num(ev.xdata)}"]
        for ln in ax.get_lines():
            if ln is self.vline:
                continue
            x = np.asarray(ln.get_xdata(), float)
            y = np.asarray(ln.get_ydata(), float)
            if x.size < 3 or not np.all(np.isfinite(x)):
                continue
            if ev.xdata < np.nanmin(x) or ev.xdata > np.nanmax(x):
                continue
            i = int(np.nanargmin(np.abs(x - ev.xdata)))
            if not math.isfinite(y[i]):
                continue
            name = ln.get_gid() or plain(ax.get_ylabel().split(" (")[0]) or "y"
            parts.append(f"{plain(name)} {_num(y[i])}")
        self.readout.setText("    ".join(parts))
        if self.vline is None or self.vline.axes is not ax:
            self.vline = ax.axvline(ev.xdata, color="#9AA0A8", lw=0.8, ls="--", zorder=0)
        else:
            self.vline.set_xdata([ev.xdata, ev.xdata])
        self.canvas.draw_idle()

    def set_stale(self, stale, ts=""):
        if stale:
            self.stale.show_message("warn", f"Inputs changed after the run of {ts}. "
                                    "These plots belong to the previous inputs.")
        else:
            self.stale.hide()
