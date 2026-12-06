"""File menu (backstage): Save, Save As, Open, Close, Export, Recent, New,
License, Bug Reporting, Options, Help, About, Exit."""
from __future__ import annotations

import io
import json
import os
import platform
import sys
import zipfile
from datetime import datetime

from PySide6.QtCore import QPointF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame,
                               QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QTextBrowser, QToolButton,
                               QVBoxLayout, QWidget, QAbstractItemView)

from .. import APP_NAME, __version__
from ..results.summary import ASSUMPTIONS
from . import theme
from .icons import icon, pixmap
from .widgets import InfoBar, scroll


# ------------------------------------------------------------------ helpers
class BackItem(QPushButton):
    """Left-panel page item; draws the small pointer notch when selected."""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self.isChecked():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.SURFACE))
            h, w = self.height(), self.width()
            p.drawPolygon(QPolygonF([QPointF(w, h / 2 - 7), QPointF(w - 7, h / 2), QPointF(w, h / 2 + 7)]))
            p.end()


def _title(text):
    t = QLabel(text)
    t.setObjectName("BackTitle")
    return t


def _content(w):
    w.setObjectName("BackContent")
    w.setAttribute(Qt.WA_StyledBackground, True)


def _page():
    w = QWidget()
    _content(w)
    lay = QVBoxLayout(w)
    lay.setContentsMargins(16, 14, 24, 16)
    lay.setSpacing(10)
    return w, lay


def _tile(icon_name, text, tip=""):
    b = QPushButton()
    b.setObjectName("Tile")
    b.setFixedSize(112, 104)
    v = QVBoxLayout(b)
    v.setContentsMargins(4, 10, 4, 6)
    v.setSpacing(6)
    i = QLabel()
    i.setPixmap(pixmap(icon_name, 40))
    i.setAlignment(Qt.AlignCenter)
    i.setAttribute(Qt.WA_TransparentForMouseEvents)
    t = QLabel(text)
    t.setAlignment(Qt.AlignCenter)
    t.setWordWrap(True)
    t.setAttribute(Qt.WA_TransparentForMouseEvents)
    v.addWidget(i)
    v.addWidget(t)
    b.setToolTip(tip)
    return b


def _elide_middle(path, n=70):
    return path if len(path) <= n else path[: n // 2 - 2] + "..." + path[-(n // 2 - 1):]


# -------------------------------------------------------------------- pages
class InfoPage(QWidget):
    """Project information saved in the project file."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(_title("Info"))
        self.path = QLabel()
        self.path.setObjectName("Muted")
        self.path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.path)
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(6)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Project title")
        self.author = QLineEdit()
        self.author.setPlaceholderText("Name")
        self.revision = QLineEdit()
        self.revision.setPlaceholderText("A")
        self.revision.setFixedWidth(80)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Design notes, decisions, sources of input data")
        for r, (lab, w) in enumerate((("Title", self.title), ("Author", self.author),
                                      ("Revision", self.revision), ("Notes", self.notes))):
            l = QLabel(lab)
            l.setAlignment(Qt.AlignRight | Qt.AlignTop if lab == "Notes" else Qt.AlignRight | Qt.AlignVCenter)
            g.addWidget(l, r, 0)
            g.addWidget(w, r, 1)
        for w in (self.title, self.author, self.revision):
            w.textEdited.connect(lambda *_: self.changed.emit())
        self.notes.textChanged.connect(self.changed.emit)
        box = QWidget()
        box.setMaximumWidth(720)
        box.setLayout(g)
        lay.addWidget(box, 1)
        self.stats = QLabel()
        self.stats.setObjectName("Muted")
        lay.addWidget(self.stats)

    def load(self, meta: dict, path: str | None):
        for w, k in ((self.title, "title"), (self.author, "author"), (self.revision, "revision")):
            w.blockSignals(True)
            w.setText(meta.get(k, ""))
            w.blockSignals(False)
        self.notes.blockSignals(True)
        self.notes.setPlainText(meta.get("notes", ""))
        self.notes.blockSignals(False)
        self.path.setText(path or "Not saved yet")

    def meta(self) -> dict:
        return {"title": self.title.text().strip(), "author": self.author.text().strip(),
                "revision": self.revision.text().strip(), "notes": self.notes.toPlainText()}

    def set_stats(self, text):
        self.stats.setText(text)


class RecentPage(QWidget):
    open_path = Signal(str)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        _content(self)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 24, 16)
        self.box = QWidget()
        self.box.setFixedWidth(560)
        self.lay = QVBoxLayout(self.box)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(2)
        outer.addWidget(self.box)
        outer.addStretch(1)

    def refresh(self):
        while self.lay.count():
            wdg = self.lay.takeAt(0).widget()
            if wdg is not None:
                wdg.setParent(None)
                wdg.deleteLater()
        self.lay.addWidget(_title("Recent Projects"))
        self.lay.addSpacing(4)
        items = self.settings.recent()
        if not items:
            e = QLabel("No recent projects.")
            e.setObjectName("Muted")
            self.lay.addWidget(e)
        for i in items:
            self.lay.addWidget(self._row(i))
        if any(not i.get("pinned") for i in items):
            clr = QPushButton("Clear unpinned projects")
            clr.setObjectName("LinkButton")
            clr.clicked.connect(lambda: (self.settings.clear_recent(), self.refresh()))
            self.lay.addSpacing(6)
            self.lay.addWidget(clr, 0, Qt.AlignLeft)

    def _row(self, item):
        path = item["path"]
        exists = os.path.exists(path)
        row = QFrame()
        row.setObjectName("RecentRow")
        row.setCursor(Qt.PointingHandCursor)
        h = QHBoxLayout(row)
        h.setContentsMargins(6, 3, 4, 3)
        h.setSpacing(8)
        ic = QLabel()
        ic.setPixmap(pixmap("project", 30))
        h.addWidget(ic)
        v = QVBoxLayout()
        v.setSpacing(0)
        name = QLabel(os.path.splitext(os.path.basename(path))[0])
        sub = QLabel(_elide_middle(path) if exists else _elide_middle(path) + "   (not found)")
        sub.setStyleSheet(f"color: {theme.MUTED if exists else theme.BAD}; font-size: 8pt;")
        v.addWidget(name)
        v.addWidget(sub)
        h.addLayout(v, 1)
        pin = QToolButton()
        pin.setObjectName("PinButton")
        pin.setIcon(icon("pinned" if item.get("pinned") else "pin", 16))
        pin.setToolTip("Unpin" if item.get("pinned") else "Pin to list")
        pin.clicked.connect(lambda: (self.settings.toggle_pin(path), self.refresh()))
        h.addWidget(pin)
        row.setToolTip(path)
        row.mousePressEvent = lambda ev, p=path: self.open_path.emit(p) if ev.button() == Qt.LeftButton else None
        return row


class NewPage(QWidget):
    new_project = Signal(object)          # None = defaults, str = template file

    def __init__(self, examples_dir):
        super().__init__()
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        grid = QGridLayout()
        grid.setSpacing(10)
        t = _tile("new", "New Project", "Start from the model's default inputs")
        t.clicked.connect(lambda: self.new_project.emit(None))
        grid.addWidget(t, 0, 0)
        k = 1
        lay.addLayout(grid)
        if os.path.isdir(examples_dir):
            lab = QLabel("Examples")
            lab.setObjectName("BackTitle")
            lay.addSpacing(10)
            lay.addWidget(lab)
            eg = QGridLayout()
            eg.setSpacing(10)
            k = 0
            for f in sorted(os.listdir(examples_dir)):
                if not f.lower().endswith((".sdsp", ".json")):
                    continue
                path = os.path.join(examples_dir, f)
                title, desc = self._meta(path)
                b = _tile("project", title, desc)
                b.clicked.connect(lambda _=False, p=path: self.new_project.emit(p))
                eg.addWidget(b, 0, k)
                k += 1
            eg.setColumnStretch(k, 1)
            lay.addLayout(eg)
        grid.setColumnStretch(1, 1)
        lay.addStretch(1)

    @staticmethod
    def _meta(path):
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            return d.get("title", os.path.basename(path)), d.get("description", "")
        except (OSError, ValueError):
            return os.path.basename(path), ""


class ExportPage(QWidget):
    export = Signal(str)

    def __init__(self):
        super().__init__()
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(_title("Export Results"))
        self.state = QLabel()
        self.state.setObjectName("Muted")
        lay.addWidget(self.state)
        grid = QGridLayout()
        grid.setSpacing(10)
        self.tiles = []
        for k, (key, ic, text, tip) in enumerate((
                ("pdf", "pdf", "Report\n(PDF)", "Numbered tables, all figures with legends, inputs"),
                ("xlsx", "excel", "Workbook\n(Excel)", "Results, inputs and all time histories"),
                ("csv", "csv", "Data\n(CSV files)", "Five CSV files at full precision"),
                ("png", "image", "Figures\n(PNG)", "All figures as images, with a legends file"),
                ("txt", "text", "Summary\n(TXT)", "Result tables as plain text"))):
            t = _tile(ic, text, tip)
            t.clicked.connect(lambda _=False, kk=key: self.export.emit(kk))
            grid.addWidget(t, 0, k)
            self.tiles.append(t)
        grid.setColumnStretch(len(self.tiles), 1)
        lay.addLayout(grid)
        lay.addStretch(1)

    def set_result(self, res, stale=False):
        for t in self.tiles:
            t.setEnabled(res is not None)
        if res is None:
            self.state.setText("Run the analysis first. Exports use the results of the last run.")
        else:
            self.state.setText(f"Results of the run at {res.timestamp}"
                               + ("  (inputs have changed since)" if stale else ""))


class LicensePage(QWidget):
    """Licence status, change and removal, and third-party notices."""
    licence_changed = Signal(object)

    def __init__(self, licence=None):
        super().__init__()
        _content(self)
        self.licence = licence
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(_title("License"))
        self.info = InfoBar()
        lay.addWidget(self.info)
        g = QGridLayout()
        g.setHorizontalSpacing(30)
        g.setVerticalSpacing(5)
        self.vals = {}
        for r, key in enumerate(("Status", "Edition", "Licensed to", "Licence ID", "Valid until",
                                 "Registered computer", "This computer", "Version")):
            lab = QLabel(key)
            lab.setObjectName("Muted")
            g.addWidget(lab, r, 0)
            v = QLabel()
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(v, r, 1)
            self.vals[key] = v
        copy = QPushButton("Copy")
        copy.setObjectName("LinkButton")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.vals["This computer"].text()))
        g.addWidget(copy, 6, 2, Qt.AlignLeft)
        g.setColumnStretch(3, 1)
        lay.addLayout(g)
        row = QHBoxLayout()
        self.change = QPushButton("Change licence...")
        self.change.clicked.connect(self._change)
        self.remove = QPushButton("Remove licence from this computer")
        self.remove.clicked.connect(self._remove)
        row.addWidget(self.change)
        row.addWidget(self.remove)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(14)
        lab = QLabel("Third-party components")
        lab.setStyleSheet("font-weight: 600;")
        lay.addWidget(lab)
        rows = self._components()
        t = QTableWidget(len(rows), 3)
        t.setHorizontalHeaderLabels(["Component", "Version", "Licence"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.NoSelection)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        for i, row_ in enumerate(rows):
            for j, v in enumerate(row_):
                t.setItem(i, j, QTableWidgetItem(v))
        t.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        t.setColumnWidth(0, 200)
        t.setColumnWidth(1, 110)
        t.verticalHeader().setDefaultSectionSize(22)
        t.setFixedSize(620, 26 + 22 * len(rows) + 4)
        lay.addWidget(t)
        lay.addStretch(1)
        self.refresh()

    def refresh(self):
        from ..licensing import core as lc
        L = self.licence
        v = self.vals
        v["This computer"].setText(lc.machine_id())
        v["Version"].setText(__version__)
        if L is None:
            v["Status"].setText("Not activated")
            for k in ("Edition", "Licensed to", "Licence ID", "Valid until", "Registered computer"):
                v[k].setText("")
            self.remove.setEnabled(False)
            return
        days = L.days_left()
        v["Status"].setText("Active")
        v["Status"].setStyleSheet(f"color: {theme.OK}; font-weight: 600;")
        v["Edition"].setText(L.edition)
        v["Licensed to"].setText(L.licensee + (f" ({L.email})" if L.email else ""))
        v["Licence ID"].setText(L.id)
        v["Valid until"].setText("No expiry" if days is None else
                                 f"{L.expires} ({days} day{'s' if days != 1 else ''} left)")
        v["Registered computer"].setText("Any computer (site licence)" if L.machine == "*" else L.machine)
        self.remove.setEnabled(os.path.exists(lc.user_license_path()))
        if days is not None and days <= lc.WARN_DAYS:
            self.info.show_message("warn", f"The licence expires in {days} day{'s' if days != 1 else ''}. "
                                   "Contact your supplier to renew it.")
        elif L.watermark:
            self.info.show_message("info", f"{L.edition} edition: reports and figures carry the note "
                                   f"\u201c{L.watermark}\u201d")
        else:
            self.info.hide()

    def _change(self):
        from .license_dialog import ActivationDialog
        d = ActivationDialog(parent=self, startup=False)
        if d.exec() and d.licence is not None:
            self.licence = d.licence
            self.refresh()
            self.licence_changed.emit(d.licence)

    def _remove(self):
        from PySide6.QtWidgets import QMessageBox
        from ..licensing import core as lc
        r = QMessageBox.question(self, "Remove licence",
                                 "Remove the licence from this computer? The program will ask for a "
                                 "licence key the next time it starts.", QMessageBox.Yes | QMessageBox.No,
                                 QMessageBox.No)
        if r == QMessageBox.Yes:
            lc.remove_user_license()
            self.remove.setEnabled(False)
            self.info.show_message("info", "The licence was removed. It stays active until you close the program.")

    @staticmethod
    def _components():
        def ver(mod):
            try:
                return __import__(mod).__version__
            except Exception:  # noqa: BLE001
                return ""
        import PySide6
        from PySide6.QtCore import qVersion
        return [("Python", platform.python_version(), "Python Software Foundation License"),
                ("Qt", qVersion(), "LGPL v3"),
                ("Qt for Python (PySide6)", PySide6.__version__, "LGPL v3"),
                ("NumPy", ver("numpy"), "BSD 3-Clause"),
                ("SciPy", ver("scipy"), "BSD 3-Clause"),
                ("Matplotlib", ver("matplotlib"), "Matplotlib License (PSF based)"),
                ("openpyxl", ver("openpyxl"), "MIT"),
                ("ReportLab", ver("reportlab"), "BSD"),
                ("Pillow", ver("PIL"), "MIT-CMU (HPND)")]


class BugPage(QWidget):
    def __init__(self, get_project_json, log_path):
        super().__init__()
        self.get_project_json = get_project_json
        self.log_path = log_path
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(_title("Bug Reporting"))
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)
        self.summary = QLineEdit()
        self.summary.setPlaceholderText("Short summary")
        self.details = QPlainTextEdit()
        self.details.setPlaceholderText("What happened, what you expected, and the steps to reproduce it.")
        self.details.setFixedHeight(150)
        form.addWidget(QLabel("Summary:"), 0, 0)
        form.addWidget(self.summary, 0, 1)
        form.addWidget(QLabel("Details:"), 1, 0, Qt.AlignTop)
        form.addWidget(self.details, 1, 1)
        self.inc_project = QCheckBox("Attach the current project inputs")
        self.inc_project.setChecked(True)
        self.inc_log = QCheckBox("Attach the application log")
        self.inc_log.setChecked(True)
        form.addWidget(self.inc_project, 2, 1)
        form.addWidget(self.inc_log, 3, 1)
        box = QWidget()
        box.setLayout(form)
        box.setMaximumWidth(640)
        lay.addWidget(box)
        btns = QHBoxLayout()
        b1 = QPushButton("Save report...")
        b1.clicked.connect(self.save)
        b2 = QPushButton("Copy to clipboard")
        b2.clicked.connect(self.copy)
        btns.addWidget(b1)
        btns.addWidget(b2)
        btns.addStretch(1)
        lay.addLayout(btns)
        self.msg = InfoBar()
        self.msg.setMaximumWidth(640)
        lay.addWidget(self.msg)
        lay.addStretch(1)

    def _text(self):
        return "\n".join([
            f"{APP_NAME} {__version__} bug report", f"Created: {datetime.now():%Y-%m-%d %H:%M}",
            f"System: {platform.platform()}", f"Python: {sys.version.split()[0]}", "",
            f"Summary: {self.summary.text().strip()}", "", self.details.toPlainText().strip(), ""])

    def copy(self):
        QApplication.clipboard().setText(self._text())
        self.msg.show_message("ok", "Report text copied to the clipboard.")

    def save(self):
        start = os.path.join(os.path.expanduser("~"), f"sds_bug_report_{datetime.now():%Y%m%d_%H%M}.zip")
        p, _ = QFileDialog.getSaveFileName(self, "Save bug report", start, "Zip archive (*.zip)")
        if not p:
            return
        try:
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("report.txt", self._text())
                if self.inc_project.isChecked():
                    js = self.get_project_json()
                    if js:
                        z.writestr("project.sdsp", js)
                if self.inc_log.isChecked() and os.path.exists(self.log_path):
                    z.write(self.log_path, "app.log")
        except OSError as e:
            self.msg.show_message("error", f"The report could not be saved: {e}")
            return
        folder = os.path.dirname(p)
        self.msg.show_message("ok", f"Saved {p}", "Open folder",
                              lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))


class OptionsPage(QWidget):
    recent_changed = Signal()
    figures_changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(4)
        lay.addWidget(_title("Options"))

        def box(title):
            b = QGroupBox(title)
            b.setMaximumWidth(560)
            g = QGridLayout(b)
            g.setContentsMargins(8, 6, 8, 6)
            g.setHorizontalSpacing(10)
            lay.addWidget(b)
            return g

        g = box("General")
        self.intro = QCheckBox("Show the intro screen at startup")
        self.intro.setChecked(self.s.get("show_intro"))
        self.intro.toggled.connect(lambda v: self.s.set("show_intro", v))
        self.after = QCheckBox("Show the Results tab after a successful run")
        self.after.setChecked(self.s.get("results_after_run"))
        self.after.toggled.connect(lambda v: self.s.set("results_after_run", v))
        g.addWidget(self.intro, 0, 0, 1, 3)
        g.addWidget(self.after, 1, 0, 1, 3)

        g = box("Recent projects")
        g.addWidget(QLabel("Projects in the list:"), 0, 0)
        self.nrec = QSpinBox()
        self.nrec.setRange(1, 30)
        self.nrec.setFixedWidth(70)
        self.nrec.setValue(self.s.get("recent_max"))
        self.nrec.valueChanged.connect(lambda v: self.s.set("recent_max", v))
        g.addWidget(self.nrec, 0, 1)
        clr = QPushButton("Clear list")
        clr.clicked.connect(lambda: (self.s.clear_recent(), self.recent_changed.emit()))
        g.addWidget(clr, 0, 2)
        g.setColumnStretch(3, 1)

        g = box("Export")
        g.addWidget(QLabel("Image resolution:"), 0, 0)
        self.dpi = QSpinBox()
        self.dpi.setRange(72, 600)
        self.dpi.setSuffix(" dpi")
        self.dpi.setFixedWidth(90)
        self.dpi.setValue(self.s.get("export_dpi"))
        self.dpi.valueChanged.connect(lambda v: self.s.set("export_dpi", v))
        g.addWidget(self.dpi, 0, 1, Qt.AlignLeft)
        g.addWidget(QLabel("Default folder:"), 1, 0)
        self.folder = QLineEdit(self.s.export_dir())
        self.folder.setReadOnly(True)
        self.folder.setMinimumWidth(300)
        g.addWidget(self.folder, 1, 1)
        br = QPushButton("Browse...")
        br.clicked.connect(self._browse)
        g.addWidget(br, 1, 2)

        g = box("Figures")
        g.addWidget(QLabel("Line style:"), 0, 0)
        self.pstyle = QComboBox()
        self.pstyle.addItem("Publication (black line types)", "publication")
        self.pstyle.addItem("Colour", "colour")
        self.pstyle.setCurrentIndex(max(self.pstyle.findData(self.s.get("plot_style")), 0))
        self.pstyle.currentIndexChanged.connect(lambda *_: self._fig("plot_style", self.pstyle.currentData()))
        g.addWidget(self.pstyle, 0, 1)
        g.addWidget(QLabel("Plot area:"), 1, 0)
        self.aspect = QComboBox()
        for k, t in (("1:1", "Square (1:1)"), ("3:4", "Landscape (3:4)"), ("fill", "Fill the window")):
            self.aspect.addItem(t, k)
        self.aspect.setCurrentIndex(max(self.aspect.findData(self.s.get("plot_aspect")), 0))
        self.aspect.currentIndexChanged.connect(lambda *_: self._fig("plot_aspect", self.aspect.currentData()))
        g.addWidget(self.aspect, 1, 1)
        g.setColumnStretch(2, 1)

        g = box("Report")
        self.rep = {}
        for r, (key, lab, ph) in enumerate((("report_org", "Organisation:", "Shown in the page footer"),
                                            ("report_author", "Prepared by:", "Your name"))):
            g.addWidget(QLabel(lab), r, 0)
            e = QLineEdit(self.s.get(key))
            e.setPlaceholderText(ph)
            e.editingFinished.connect(lambda k=key, w=e: self.s.set(k, w.text().strip()))
            g.addWidget(e, r, 1, 1, 2)
            self.rep[key] = e
        g.addWidget(QLabel("Logo:"), 2, 0)
        self.logo = QLineEdit(self.s.get("report_logo"))
        self.logo.setReadOnly(True)
        self.logo.setPlaceholderText("None")
        g.addWidget(self.logo, 2, 1)
        lb = QHBoxLayout()
        b1 = QPushButton("Browse...")
        b1.clicked.connect(self._pick_logo)
        b2 = QPushButton("Clear")
        b2.clicked.connect(lambda: (self.s.set("report_logo", ""), self.logo.setText("")))
        lb.addWidget(b1)
        lb.addWidget(b2)
        g.addLayout(lb, 2, 2)

        g = box("Recovery")
        g.addWidget(QLabel("Save a recovery copy every"), 0, 0)
        self.auto = QSpinBox()
        self.auto.setRange(0, 60)
        self.auto.setSuffix(" min")
        self.auto.setSpecialValueText("Off")
        self.auto.setFixedWidth(80)
        self.auto.setValue(self.s.get("autosave_min"))
        self.auto.valueChanged.connect(lambda v: (self.s.set("autosave_min", v), self.figures_changed.emit()))
        g.addWidget(self.auto, 0, 1)
        g.setColumnStretch(2, 1)
        lay.addStretch(1)

    def _fig(self, key, value):
        self.s.set(key, value)
        self.figures_changed.emit()

    def _pick_logo(self):
        p, _ = QFileDialog.getOpenFileName(self, "Report logo", "", "Images (*.png *.jpg *.jpeg)")
        if p:
            self.s.set("report_logo", p)
            self.logo.setText(p)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Default export folder", self.s.export_dir())
        if d:
            self.s.set("export_dir", d)
            self.folder.setText(d)


HELP_HTML = """
<style> h3 {{ margin: 10px 0 4px 0; }} td {{ padding: 1px 12px 1px 0; }} </style>
<h3>Getting started</h3>
<ol>
<li>File &gt; New, then New Project (or an example).</li>
<li>Enter your data on the Inputs tab. Each field shows its unit; hover a label for details.</li>
<li>Run Analysis (F5). Inputs are checked first and problems are marked next to the field.</li>
<li>Review the Results and Plots tabs, then export from the ribbon or File &gt; Export.</li>
<li>Save the project (Ctrl+S) to reopen it later.</li>
</ol>
<h3>Keyboard shortcuts</h3>
<table>
<tr><td>Ctrl+N</td><td>New project</td></tr><tr><td>Ctrl+O</td><td>Open project</td></tr>
<tr><td>Ctrl+S / Ctrl+Shift+S</td><td>Save / Save As</td></tr>
<tr><td>F5 or Ctrl+R</td><td>Run analysis</td></tr><tr><td>Esc</td><td>Close the File menu</td></tr>
</table>
<h3>Sign conventions</h3>
<p>ISO 8855: x forward, y left, z up. A positive steering angle turns the vehicle left.
A right turn therefore has a negative steering-wheel amplitude, for example −70°.</p>
<h3>Model assumptions</h3>
<ul>{assumptions}</ul>
<h3>Installation check</h3>
<p><code>SteeringDesignStudio.exe --self-test &lt;folder&gt;</code> runs the model on the default inputs,
compares the results with the original MATLAB values and writes every export format.
The verdict is in <code>selftest.txt</code>.</p>
"""


class HelpPage(QWidget):
    def __init__(self):
        super().__init__()
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.addWidget(_title("Help"))
        tb = QTextBrowser()
        tb.setOpenExternalLinks(True)
        tb.setStyleSheet("QTextBrowser { border: none; background: white; }")
        tb.setHtml(HELP_HTML.format(assumptions="".join(f"<li>{a}</li>" for a in ASSUMPTIONS)))
        tb.setMaximumWidth(760)
        lay.addWidget(tb, 1)


class AboutPage(QWidget):
    def __init__(self, intro_path, log_dir):
        super().__init__()
        _content(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(_title("About"))
        if os.path.exists(intro_path):
            img = QLabel()
            pm = QPixmap(intro_path)
            img.setPixmap(pm.scaledToWidth(520, Qt.SmoothTransformation))
            img.setStyleSheet("border: 1px solid #C8C8C8;")
            lay.addWidget(img, 0, Qt.AlignLeft)
        t = QLabel(
            f"<b>{APP_NAME}</b> &nbsp; version {__version__}<br>"
            "Rack-and-pinion steering system design.<br><br>"
            "Method after M. Drakulić, L. Stojnić, I. Blagojević, A. Đurić and S. Perić, "
            "<i>Development of mathematical model for design of vehicle steering system</i>, "
            "IOP Conf. Ser.: Mater. Sci. Eng. 1271 (2022) 012009. Results are verified against the "
            "reference MATLAB implementation.<br><br>"
            f"Log files: {log_dir}")
        t.setWordWrap(True)
        t.setTextFormat(Qt.RichText)
        t.setTextInteractionFlags(Qt.TextSelectableByMouse)
        t.setMaximumWidth(620)
        lay.addWidget(t)
        lay.addStretch(1)


# ---------------------------------------------------------------- backstage
class Backstage(QWidget):
    action = Signal(str)               # save, saveas, open, close, exit
    new_project = Signal(object)
    open_path = Signal(str)
    export = Signal(str)

    def __init__(self, settings, examples_dir, intro_path, log_path, get_project_json, licence=None):
        super().__init__()
        self.settings = settings
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        nav = QFrame()
        nav.setObjectName("BackstageNav")
        nav.setFixedWidth(176)
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(0, 8, 0, 8)
        nl.setSpacing(0)
        self.stack = QStackedWidget()
        self.stack.setObjectName("BackStack")
        self.recent = RecentPage(settings)
        self.newp = NewPage(examples_dir)
        self.exportp = ExportPage()
        self.options = OptionsPage(settings)
        self.info = InfoPage()
        self.pages = {"info": self.info, "recent": self.recent, "new": self.newp, "export": self.exportp,
                      "license": LicensePage(licence), "bug": BugPage(get_project_json, log_path),
                      "options": scroll(self.options), "help": HelpPage(),
                      "about": AboutPage(intro_path, os.path.dirname(log_path))}
        for p in self.pages.values():
            self.stack.addWidget(p)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.items = {}
        self.action_buttons = {}

        def act(key, text, ic):
            b = QPushButton("  " + text)
            b.setObjectName("BackAction")
            b.setIcon(icon(ic, 16))
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(lambda: self.action.emit(key))
            nl.addWidget(b)
            self.action_buttons[key] = b

        def page(key, text, ic=None):
            b = BackItem(("  " + text) if ic else text)
            b.setObjectName("BackItem" if not ic else "BackAction")
            if ic:
                b.setIcon(icon(ic, 16))
                b.setIconSize(QSize(16, 16))
            b.setCheckable(True)
            b.clicked.connect(lambda: self.show_page(key))
            self.group.addButton(b)
            nl.addWidget(b)
            self.items[key] = b

        act("save", "Save", "save")
        act("saveas", "Save As", "saveas")
        act("open", "Open", "open")
        act("close", "Close", "close")
        nl.addSpacing(6)
        page("info", "Info")
        page("recent", "Recent")
        page("new", "New")
        page("export", "Export")
        page("license", "License")
        page("bug", "Bug Reporting")
        nl.addSpacing(6)
        page("options", "Options", "options")
        page("help", "Help", "help")
        page("about", "About", "about")
        act("exit", "Exit", "exit")
        nl.addStretch(1)
        h.addWidget(nav)
        h.addWidget(self.stack, 1)

        self.recent.open_path.connect(self.open_path.emit)
        self.newp.new_project.connect(self.new_project.emit)
        self.exportp.export.connect(self.export.emit)
        self.options.recent_changed.connect(self.recent.refresh)

    def show_page(self, key):
        if key == "recent":
            self.recent.refresh()
        self.items[key].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])

    def set_project_state(self, project_open: bool):
        for k in ("save", "saveas", "close"):
            self.action_buttons[k].setEnabled(project_open)
        self.items["info"].setVisible(project_open)
