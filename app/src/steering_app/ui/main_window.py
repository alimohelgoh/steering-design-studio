"""Main window: tab row (File + views), ribbon, pages, status bar, project and run flow."""
from __future__ import annotations

import logging
import os

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QProgressBar, QPushButton, QStackedWidget,
                               QStatusBar, QToolButton, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..core.model import AnalysisOptions
from ..core.params import default_params
from ..export import exporters
from ..validation.validators import validate_inputs
from . import theme
from .backstage import Backstage
from .compare_page import ComparePage
from .study_page import StudyPage
from .export_actions import ExportActions
from .icons import icon, pixmap
from .inputs_page import InputsPage
from .plots_page import PlotsPage
from .results_page import ResultsPage
from .settings import AppSettings
from .worker import AnalysisWorker

log = logging.getLogger("steering_app")
PROJECT_FILTER = "Steering Design Studio project (*.sdsp);;Configuration (*.json);;All files (*)"
VIEWS = ("Inputs", "Results", "Plots", "Study", "Compare")
UNDO_LIMIT = 100


class MainWindow(QMainWindow):
    def __init__(self, resource_path=None, log_path="", licence=None):
        super().__init__()
        self.licence = licence
        self.meta = {}
        self.extra_dirty = False
        self.undo_stack, self.redo_stack = [], []
        self._undo_busy = False
        self.res_path = resource_path or (lambda *p: os.path.join(*p))
        self.settings = AppSettings()
        self.result = None
        self.result_snapshot = None
        self.worker = None
        self.project_open = False
        self.project_path = None
        self.saved_snapshot = None
        self.setMinimumSize(1100, 700)

        central = QWidget()
        central.setObjectName("Chrome")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_tabs())
        self.ribbon = self._build_ribbon()
        root.addWidget(self.ribbon)

        self.views = QStackedWidget()
        self.inputs = InputsPage()
        self.results = ResultsPage()
        self.plots = PlotsPage(self.settings)
        self.study = StudyPage(self.settings, self._base_inputs)
        self.compare = ComparePage(self.settings)
        for v in (self.inputs, self.results, self.plots, self.study, self.compare):
            self.views.addWidget(v)
        self.views.setObjectName("Page")
        self.backstage = Backstage(self.settings, self.res_path("examples"),
                                   self.res_path("assets", "intro.jpg"), log_path, self._project_json, licence)
        self.body = QStackedWidget()
        self.body.addWidget(self.views)
        self.body.addWidget(self.backstage)
        root.addWidget(self.body, 1)
        self.setCentralWidget(central)
        self._build_status()

        self.exports = ExportActions(self, self.settings, self._notify, self._plot_style, self._report_info)
        self._apply_licence(licence)
        self.backstage.pages["license"].licence_changed.connect(self._apply_licence)
        self.backstage.options.figures_changed.connect(self._options_changed)
        self.backstage.info.changed.connect(self._meta_changed)
        for pg in (self.study, self.compare):
            pg.status.connect(lambda kind, text: self._set_status(text, kind))
            pg.busy.connect(lambda _b: self._refresh_state())
        self.compare.changed.connect(self._meta_changed)
        self._undo_timer = QTimer(self)
        self._undo_timer.setSingleShot(True)
        self._undo_timer.setInterval(500)
        self._undo_timer.timeout.connect(self._push_undo)
        self._autosave = QTimer(self)
        self._autosave.timeout.connect(self._write_recovery)
        self._options_changed()
        self.inputs.changed.connect(self._inputs_changed)
        self.results.run_now.connect(self.run_analysis)
        self.backstage.action.connect(self._file_action)
        self.backstage.new_project.connect(self.new_project)
        self.backstage.open_path.connect(self.open_project)
        self.backstage.export.connect(self._export)

        for seq, fn in (("Ctrl+N", lambda: self.show_file("new")), ("Ctrl+O", self.open_dialog),
                        ("Ctrl+S", self.save), ("Ctrl+Shift+S", self.save_as),
                        ("F5", self.run_analysis), ("Ctrl+R", self.run_analysis),
                        ("Ctrl+Z", self.undo), ("Ctrl+Y", self.redo), ("Ctrl+Shift+Z", self.redo),
                        ("Escape", self.hide_file)):
            QShortcut(QKeySequence(seq), self, fn)

        self._refresh_state()
        self.show_file("recent" if self.settings.recent() else "new")

    # =============================================================== chrome
    def _build_tabs(self):
        row = QFrame()
        row.setObjectName("TabRow")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(4, 4, 6, 0)
        lay.setSpacing(2)
        self.qat = {}
        for key, ic, tip, fn in (("save", "save", "Save (Ctrl+S)", lambda: self.save()),
                                 ("undo", "undo", "Undo (Ctrl+Z)", lambda: self.undo()),
                                 ("redo", "redo", "Redo (Ctrl+Y)", lambda: self.redo())):
            b = QToolButton()
            b.setObjectName("QuickAccess")
            b.setIcon(icon(ic, 16))
            b.setIconSize(QSize(16, 16))
            b.setToolTip(tip)
            b.setAutoRaise(True)
            b.clicked.connect(fn)
            lay.addWidget(b, 0, Qt.AlignVCenter)
            self.qat[key] = b
        lay.addSpacing(8)
        self.file_tab = QPushButton("File")
        self.file_tab.setObjectName("FileTab")
        self.file_tab.setCheckable(True)
        self.file_tab.clicked.connect(lambda: self.show_file() if self.file_tab.isChecked() else self.hide_file())
        lay.addWidget(self.file_tab, 0, Qt.AlignBottom)
        self.view_group = QButtonGroup(self)
        self.view_tabs = []
        for i, name in enumerate(VIEWS):
            b = QPushButton(name)
            b.setObjectName("ViewTab")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=i: self.show_view(k))
            self.view_group.addButton(b, i)
            self.view_tabs.append(b)
            lay.addWidget(b, 0, Qt.AlignBottom)
        lay.addStretch(1)
        hb = QToolButton()
        hb.setObjectName("HelpCorner")
        hb.setIcon(icon("help", 16))
        hb.setToolTip("Help")
        hb.clicked.connect(lambda: self.show_file("help"))
        lay.addWidget(hb, 0, Qt.AlignVCenter)
        return row

    def _build_ribbon(self):
        rb = QFrame()
        rb.setObjectName("Ribbon")
        lay = QHBoxLayout(rb)
        lay.setContentsMargins(4, 3, 4, 2)
        lay.setSpacing(0)
        self.rb = {}

        def group(title, items):
            g = QVBoxLayout()
            g.setSpacing(0)
            row = QHBoxLayout()
            row.setSpacing(1)
            for key, text, ic, fn, tip in items:
                b = QToolButton()
                b.setObjectName("RibbonButton")
                b.setText(text)
                b.setIcon(icon(ic, 26))
                b.setIconSize(QSize(26, 26))
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                b.setMinimumWidth(54)
                b.setToolTip(tip)
                b.clicked.connect(fn)
                row.addWidget(b)
                self.rb[key] = b
            g.addLayout(row)
            lab = QLabel(title)
            lab.setObjectName("RibbonGroupLabel")
            lab.setAlignment(Qt.AlignCenter)
            g.addWidget(lab)
            lay.addLayout(g)
            sep = QFrame()
            sep.setObjectName("RibbonSep")
            sep.setFixedWidth(1)
            lay.addSpacing(4)
            lay.addWidget(sep)
            lay.addSpacing(4)

        group("Project", [("new", "New", "new", lambda: self.show_file("new"), "New project (Ctrl+N)"),
                          ("open", "Open", "open", self.open_dialog, "Open project (Ctrl+O)"),
                          ("save", "Save", "save", self.save, "Save project (Ctrl+S)")])
        group("Analysis", [("run", "Run", "run", self.run_analysis, "Check inputs and run the model (F5)"),
                           ("cancel", "Cancel", "stop", self.cancel_run, "Stop the running calculation"),
                           ("reset", "Defaults", "reset", self.reset_inputs, "Restore the model default inputs"),
                           ("case", "Add case", "case", self.add_case, "Keep the current results as a case to compare")])
        group("Export", [("pdf", "Report", "pdf", lambda: self._export("pdf"), "PDF report"),
                         ("xlsx", "Workbook", "excel", lambda: self._export("xlsx"), "Excel workbook"),
                         ("csv", "CSV", "csv", lambda: self._export("csv"), "CSV data files"),
                         ("png", "Figures", "image", lambda: self._export("png"), "All plots as PNG")])
        lay.addStretch(1)
        return rb

    def _build_status(self):
        sb = QStatusBar()
        sb.setSizeGripEnabled(True)
        self.setStatusBar(sb)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 0, 0, 0)
        h.setSpacing(4)
        self.status_icon = QLabel()
        self.status = QLabel()
        self.status_link = QPushButton("Open folder")
        self.status_link.setObjectName("LinkButton")
        self.status_link.hide()
        self.status_link.clicked.connect(self._open_status_folder)
        h.addWidget(self.status_icon)
        h.addWidget(self.status)
        h.addWidget(self.status_link)
        h.addStretch(1)
        sb.addWidget(w, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)               # indeterminate, no invented percentages
        self.progress.setFixedWidth(140)
        self.progress.setTextVisible(False)
        self.progress.hide()
        sb.addPermanentWidget(self.progress)
        self.stale_lbl = QLabel()
        self.stale_lbl.setStyleSheet(f"color: {theme.WARN};")
        sb.addPermanentWidget(self.stale_lbl)
        self.run_lbl = QLabel()
        sb.addPermanentWidget(self.run_lbl)
        self._folder = None
        self._set_status("Ready", "info")

    # ============================================================ navigation
    def show_view(self, i):
        if not self.project_open:
            return
        self.file_tab.setChecked(False)
        self.body.setCurrentWidget(self.views)
        self.views.setCurrentIndex(i)
        self.view_tabs[i].setChecked(True)
        if self.views.widget(i) is self.study:
            self.study.refresh_base()
        self.ribbon.show()

    def show_file(self, page=None):
        self.file_tab.setChecked(True)
        self.view_group.setExclusive(False)
        for b in self.view_tabs:
            b.setChecked(False)
        self.view_group.setExclusive(True)
        self.ribbon.hide()
        self.body.setCurrentWidget(self.backstage)
        self.backstage.exportp.set_result(self.result, self._is_stale())
        if page is None:
            cur = self.backstage.stack.currentWidget()
            page = next((k for k, v in self.backstage.pages.items() if v is cur), "recent")
        self.backstage.show_page(page)

    def hide_file(self):
        if self.project_open and self.body.currentWidget() is self.backstage:
            self.show_view(max(self.views.currentIndex(), 0))
        else:
            self.file_tab.setChecked(self.body.currentWidget() is self.backstage)

    def _set_status(self, text, kind="info", folder=None):
        names = {"info": "info", "ok": "ok", "error": "error", "warn": "warn", "busy": "run"}
        self.status_icon.setPixmap(pixmap(names[kind], 14))
        self.status.setText(text)
        self._folder = folder
        self.status_link.setVisible(folder is not None)

    def _notify(self, kind, text, folder):
        self._set_status(text, kind, folder)

    def _open_status_folder(self):
        if self._folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._folder))

    # =============================================================== state
    def _project_name(self):
        return os.path.splitext(os.path.basename(self.project_path))[0] if self.project_path else "Untitled"

    def _dirty(self):
        return self.project_open and (self.inputs.snapshot() != self.saved_snapshot or self.extra_dirty)

    def _is_stale(self):
        return self.result is not None and self.inputs.snapshot() != self.result_snapshot

    def _refresh_state(self):
        running = self.worker is not None or self.study.is_running() or self.compare.is_running()
        po = self.project_open
        for b in self.view_tabs:
            b.setEnabled(po)
        for k in ("save", "reset"):
            self.rb[k].setEnabled(po and not running)
        self.rb["run"].setEnabled(po and not running)
        self.rb["cancel"].setEnabled(self.worker is not None)
        self.rb["case"].setEnabled(po and self.result is not None and not running and not self._is_stale())
        self.qat["save"].setEnabled(po and not running)
        self.qat["undo"].setEnabled(po and not running and len(self.undo_stack) > 1)
        self.qat["redo"].setEnabled(po and not running and bool(self.redo_stack))
        self.rb["new"].setEnabled(not running)
        self.rb["open"].setEnabled(not running)
        for k in ("pdf", "xlsx", "csv", "png"):
            self.rb[k].setEnabled(self.result is not None and not running)
        self.backstage.set_project_state(po and not running)
        self.inputs.setEnabled(not running)
        if po:
            self.setWindowTitle(f"{self._project_name()}{'*' if self._dirty() else ''} - {APP_NAME}")
        else:
            self.setWindowTitle(APP_NAME)
        stale = self._is_stale()
        self.stale_lbl.setText("Results out of date" if stale else "")
        self.run_lbl.setText(f"Last run {self.result.timestamp}: {'Pass' if self.result.overall_pass else 'Fail'}"
                             if self.result else "")
        for p in (self.results, self.plots):
            p.set_stale(stale, self.result.timestamp if self.result else "")
        if po:
            nc = len(self.compare.cases)
            self.backstage.info.set_stats(f"{nc} stored case{'s' if nc != 1 else ''}. "
                                          + (f"Last run {self.result.timestamp}." if self.result else "Not run yet."))
        self.exports.res = self.result
        self.exports.project_name = self._project_name().replace(" ", "_")

    def _inputs_changed(self):
        if not self._undo_busy:
            self._undo_timer.start()
        self._refresh_state()

    # ============================================================ undo/redo
    def _reset_undo(self):
        self.undo_stack = [self.inputs.collect()]
        self.redo_stack = []

    def _push_undo(self):
        st = self.inputs.collect()
        if self.undo_stack and repr(self.undo_stack[-1]) == repr(st):
            return
        self.undo_stack.append(st)
        del self.undo_stack[:-UNDO_LIMIT]
        self.redo_stack.clear()
        self._refresh_state()

    def undo(self):
        if not self.project_open or self.worker is not None:
            return
        self._undo_timer.stop()
        self._push_undo()                  # commit a pending edit first
        if len(self.undo_stack) < 2:
            return
        self.redo_stack.append(self.undo_stack.pop())
        self._restore(self.undo_stack[-1])
        self._set_status("Undo", "info")

    def redo(self):
        if not self.project_open or self.worker is not None or not self.redo_stack:
            return
        st = self.redo_stack.pop()
        self.undo_stack.append(st)
        self._restore(st)
        self._set_status("Redo", "info")

    def _restore(self, st):
        self._undo_busy = True
        try:
            self.inputs.restore(st)
        finally:
            self._undo_busy = False
        self._refresh_state()

    # ======================================================= options/licence
    def _plot_style(self):
        return self.settings.plot_style(self.licence.watermark if self.licence else "")

    def _report_info(self):
        return {"org": self.settings.get("report_org"), "author": self.meta.get("author") or self.settings.get("report_author"),
                "logo": self.settings.get("report_logo"), "title": self.meta.get("title") or None,
                "project": self._project_name() if self.project_path else "",
                "stamp": self.licence.stamp if self.licence else ""}

    def _apply_licence(self, lic):
        self.licence = lic
        wm = lic.watermark if lic else ""
        for pg in (self.plots, self.study, self.compare):
            pg.watermark = wm
        self.plots.redraw()
        if lic is not None:
            days = lic.days_left()
            from ..licensing.core import WARN_DAYS
            if days is not None and days <= WARN_DAYS:
                self._set_status(f"The licence expires in {days} day{'s' if days != 1 else ''}. "
                                 "See File > License.", "warn")

    def _options_changed(self):
        self.plots.redraw()
        if self.study.points:
            self.study._plot()
        self.compare._plot()
        m = self.settings.get("autosave_min")
        if m > 0:
            self._autosave.start(m * 60 * 1000)
        else:
            self._autosave.stop()

    def _meta_changed(self):
        self.meta = self.backstage.info.meta()
        self.extra_dirty = True
        self._refresh_state()

    def _extras(self):
        return {"meta": self.backstage.info.meta(), "cases": self.compare.to_json()}

    # ============================================================ recovery
    @staticmethod
    def recovery_dir():
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
        return os.path.join(base, "SteeringDesignStudio", "recovery")

    def _recovery_path(self):
        return os.path.join(self.recovery_dir(), "recovery.sdsp")

    def _write_recovery(self):
        if not self._dirty() or self.worker is not None:
            return
        vr = validate_inputs(*self.inputs.collect())
        if vr.params is None:
            return
        try:
            os.makedirs(self.recovery_dir(), exist_ok=True)
            exporters.save_config(self._recovery_path(), vr.params, vr.options,
                                  recovered_from=self.project_path or "", **self._extras())
            log.info("recovery copy written")
        except OSError as e:
            log.warning("recovery copy failed: %s", e)

    def _clear_recovery(self):
        try:
            os.remove(self._recovery_path())
        except OSError:
            pass

    def offer_recovery(self):
        p = self._recovery_path()
        if not os.path.exists(p):
            return
        try:
            import json
            with open(p, encoding="utf-8") as fh:
                src = json.load(fh).get("recovered_from", "")
        except (OSError, ValueError):
            src = ""
        what = os.path.basename(src) if src else "an unsaved project"
        r = QMessageBox.question(self, APP_NAME, f"{APP_NAME} closed without saving {what}. "
                                 "Open the recovered copy?", QMessageBox.Open | QMessageBox.Discard,
                                 QMessageBox.Open)
        if r == QMessageBox.Open:
            try:
                P, opts = exporters.load_config(p)
                extras = exporters.load_extras(p)
            except exporters.ConfigError as e:
                QMessageBox.warning(self, APP_NAME, str(e))
                return
            self._load_into_ui(P, opts, None, extras)
            self.extra_dirty = True
            self._refresh_state()
            self._set_status("Recovered project opened. Save it to keep it.", "warn")
        self._clear_recovery()

    # ============================================================== cases
    def _base_inputs(self):
        if not self.project_open:
            return None
        vr = validate_inputs(*self.inputs.collect())
        return (vr.params, vr.options) if vr.params is not None else None

    def add_case(self):
        if self.result is None or self._is_stale():
            self._set_status("Run the analysis before adding a case.", "warn")
            return
        if self.compare.add_case(self.result, self.result.inputs, self.result.options):
            self.show_view(4)

    def _clear_results(self):
        self.result = None
        self.result_snapshot = None
        self.results.clear()
        self.plots.clear()

    # ============================================================= projects
    def _maybe_save(self) -> bool:
        if not self._dirty():
            return True
        r = QMessageBox.question(self, APP_NAME, f"Save changes to {self._project_name()}?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Cancel:
            return False
        if r == QMessageBox.Save:
            return self.save()
        return True

    def _load_into_ui(self, P, opts, path, extras=None):
        extras = extras or {}
        self.inputs.load(P, opts)
        self.meta = dict(extras.get("meta", {}))
        self.backstage.info.load(self.meta, path)
        self.compare.set_cases(extras.get("cases", []))
        self.study.lo.clear()
        self.extra_dirty = False
        self._reset_undo()
        self.project_open = True
        self.project_path = path
        self.saved_snapshot = self.inputs.snapshot()
        self._clear_results()
        self._refresh_state()
        self.show_view(0)

    def new_project(self, template=None):
        if self.worker is not None or not self._maybe_save():
            return
        if template:
            try:
                P, opts = exporters.load_config(template)
            except exporters.ConfigError as e:
                self._set_status(str(e), "error")
                return
        else:
            P, opts = default_params(), AnalysisOptions()
        self._load_into_ui(P, opts, None, {})
        self._set_status("New project", "info")

    def open_dialog(self):
        if self.worker is not None:
            return
        p, _ = QFileDialog.getOpenFileName(self, "Open project", self.settings.project_dir(), PROJECT_FILTER)
        if p:
            self.open_project(p)

    def open_project(self, path):
        if self.worker is not None:
            return
        if not os.path.exists(path):
            r = QMessageBox.question(self, APP_NAME, f"{path}\n\nwas not found. Remove it from the list?",
                                     QMessageBox.Yes | QMessageBox.No)
            if r == QMessageBox.Yes:
                self.settings.remove_recent(path)
                self.backstage.recent.refresh()
            return
        if not self._maybe_save():
            return
        try:
            P, opts = exporters.load_config(path)
            extras = exporters.load_extras(path)
        except exporters.ConfigError as e:
            QMessageBox.warning(self, "Open project", str(e))
            return
        self.settings.set("project_dir", os.path.dirname(path))
        self.settings.add_recent(path)
        self._load_into_ui(P, opts, path if path.lower().endswith(".sdsp") else None, extras)
        self._set_status(f"Opened {os.path.basename(path)}", "info")
        log.info("opened %s", path)

    def _validated(self):
        vr = validate_inputs(*self.inputs.collect())
        if vr.params is None:
            self.inputs.show_errors(vr)
            self.show_view(0)
            self._set_status("Correct the marked inputs first.", "error")
        return vr

    def _project_json(self):
        if not self.project_open:
            return ""
        vr = validate_inputs(*self.inputs.collect())
        return exporters.config_json(vr.params, vr.options, **self._extras()) if vr.params else ""

    def save(self) -> bool:
        if not self.project_open:
            return False
        if self.project_path is None:
            return self.save_as()
        return self._write(self.project_path)

    def save_as(self) -> bool:
        if not self.project_open:
            return False
        start = os.path.join(self.settings.project_dir(), f"{self._project_name()}.sdsp")
        p, _ = QFileDialog.getSaveFileName(self, "Save project as", start,
                                           "Steering Design Studio project (*.sdsp)")
        if not p:
            return False
        if not p.lower().endswith(".sdsp"):
            p += ".sdsp"
        return self._write(p)

    def _write(self, path) -> bool:
        vr = self._validated()
        if vr.params is None:
            return False
        try:
            exporters.save_config(path, vr.params, vr.options, **self._extras())
        except OSError as e:
            QMessageBox.warning(self, "Save project", f"The project could not be saved:\n{e}")
            return False
        self.project_path = path
        self.saved_snapshot = self.inputs.snapshot()
        self.extra_dirty = False
        self.backstage.info.load(self.backstage.info.meta(), path)
        self._clear_recovery()
        self.settings.set("project_dir", os.path.dirname(path))
        self.settings.add_recent(path)
        self._refresh_state()
        self._set_status(f"Saved {path}", "ok")
        if self.body.currentWidget() is self.backstage:
            self.hide_file()
        return True

    def close_project(self):
        if not self.project_open or self.worker is not None or not self._maybe_save():
            return
        self.project_open = False
        self.project_path = None
        self.saved_snapshot = None
        self.extra_dirty = False
        self.compare.set_cases([])
        self._clear_recovery()
        self._clear_results()
        self._refresh_state()
        self.show_file("recent" if self.settings.recent() else "new")
        self._set_status("Project closed", "info")

    def _file_action(self, key):
        {"save": self.save, "saveas": self.save_as, "open": self.open_dialog,
         "close": self.close_project, "exit": self.close}[key]()

    def reset_inputs(self):
        if not self.project_open or self.worker is not None:
            return
        r = QMessageBox.question(self, "Defaults", "Replace all inputs, including the tyre coefficients, "
                                 "with the model defaults?", QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
        if r != QMessageBox.Ok:
            return
        self.inputs.load(default_params(), AnalysisOptions())
        self._refresh_state()
        self._set_status("Default inputs restored", "info")

    def _export(self, kind):
        self.exports.res = self.result
        self.exports.run(kind)

    # ============================================================= run flow
    def run_analysis(self):
        if self.worker is not None or not self.project_open or self.study.is_running() or self.compare.is_running():
            return
        self._set_status("Checking inputs", "busy")
        vr = validate_inputs(*self.inputs.collect())
        if not vr.ok:
            self.inputs.show_errors(vr)
            self.show_view(0)
            n = vr.count()
            self._set_status(f"{n} input{'s' if n != 1 else ''} to correct. Nothing was calculated.", "error")
            return
        self.inputs.clear_errors()
        self._pending = self.inputs.snapshot()
        self.worker = AnalysisWorker(vr.params, vr.options, self)
        self.worker.stage.connect(lambda s: self._set_status(f"{s}...", "busy"))
        self.worker.succeeded.connect(self._on_success)
        self.worker.failed.connect(self._on_failure)
        self.worker.cancelled.connect(lambda: self._set_status(
            "Calculation cancelled. Previous results are unchanged.", "warn"))
        self.worker.finished.connect(self._on_finished)
        self.progress.show()
        self._refresh_state()
        log.info("analysis started")
        self.worker.start()

    def cancel_run(self):
        if self.worker is not None:
            self.worker.request_cancel()
            self.rb["cancel"].setEnabled(False)
            self._set_status("Cancelling", "busy")

    def _on_success(self, res):
        self.result = res
        self.result_snapshot = self._pending
        self.results.show_result(res)
        self.plots.show_result(res)
        verdict = "Pass" if res.overall_pass else "Fail"
        extra = f", {len(res.warnings)} model warning(s)" if res.warnings else ""
        self._set_status(f"Analysis complete. Verdict {verdict}{extra}.", "ok" if res.overall_pass else "warn")
        if self.settings.get("results_after_run"):
            self.show_view(1)
        log.info("analysis finished: %s", verdict)

    def _on_failure(self, msg, details):
        log.error("analysis failed: %s\n%s", msg, details)
        self._set_status("The calculation failed. No results were produced.", "error")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("Calculation failed")
        box.setText("The analysis could not be completed.")
        box.setInformativeText(msg)
        box.setDetailedText(details)
        box.exec()

    def _on_finished(self):
        self.progress.hide()
        self.worker.deleteLater()
        self.worker = None
        self._refresh_state()

    def closeEvent(self, ev):
        if self.worker is not None:
            self.worker.request_cancel()
            self.worker.wait(5000)
        if self.project_open and not self._maybe_save():
            ev.ignore()
            return
        for pg in (self.study, self.compare):
            if pg.worker is not None:
                pg.worker.request_cancel()
                pg.worker.wait(10000)
        self._clear_recovery()
        super().closeEvent(ev)
