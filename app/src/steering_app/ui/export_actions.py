"""Export commands shared by the ribbon and File > Export."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog

from ..export import exporters


class ExportActions:
    def __init__(self, parent, settings, notify, style_fn=None, report_fn=None):
        self.style_fn = style_fn or (lambda: None)
        self.report_fn = report_fn or (lambda: {})
        self.parent = parent
        self.settings = settings
        self.notify = notify          # notify(kind, text, folder_or_None)
        self.res = None
        self.project_name = "steering"

    def _stamp(self):
        return self.res.timestamp.replace(":", "").replace(" ", "_").replace("-", "")

    def _file(self, title, suffix, filt):
        start = os.path.join(self.settings.export_dir(), f"{self.project_name}_{self._stamp()}{suffix}")
        p, _ = QFileDialog.getSaveFileName(self.parent, title, start, filt)
        if p:
            self.settings.set("export_dir", os.path.dirname(p))
        return p

    def _dir(self, title):
        d = QFileDialog.getExistingDirectory(self.parent, title, self.settings.export_dir())
        if d:
            self.settings.set("export_dir", d)
        return d

    def _run(self, fn, target, what):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fn()
        except Exception as e:  # noqa: BLE001  reported to the user
            QApplication.restoreOverrideCursor()
            self.notify("error", f"{what} could not be written: {e}", None)
            return
        QApplication.restoreOverrideCursor()
        folder = target if os.path.isdir(target) else os.path.dirname(target)
        self.notify("ok", f"{what} saved: {target}", folder)

    def run(self, kind):
        if self.res is None:
            self.notify("warn", "Run the analysis before exporting.", None)
            return
        if kind == "pdf":
            p = self._file("Save report", ".pdf", "PDF (*.pdf)")
            if p:
                self._run(lambda: exporters.export_pdf(p, self.res, self.style_fn(), self.report_fn()), p, "Report")
        elif kind == "xlsx":
            p = self._file("Save workbook", ".xlsx", "Excel workbook (*.xlsx)")
            if p:
                self._run(lambda: exporters.export_xlsx(p, self.res, self.report_fn()), p, "Workbook")
        elif kind == "txt":
            p = self._file("Save text report", ".txt", "Text (*.txt)")
            if p:
                self._run(lambda: exporters.export_txt(p, self.res), p, "Text report")
        elif kind == "csv":
            d = self._dir("Folder for the CSV files")
            if d:
                d = os.path.join(d, f"{self.project_name}_csv_{self._stamp()}")
                self._run(lambda: exporters.export_csv(d, self.res), d, "CSV files")
        elif kind == "png":
            d = self._dir("Folder for the figures")
            if d:
                d = os.path.join(d, f"{self.project_name}_figures_{self._stamp()}")
                dpi = self.settings.get("export_dpi")
                self._run(lambda: exporters.export_pngs(d, self.res, dpi=dpi, style=self.style_fn()), d, "Figures")
