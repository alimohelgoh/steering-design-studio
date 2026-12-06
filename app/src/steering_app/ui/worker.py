"""Background execution of the model so the window stays responsive."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QThread, Signal

from ..core.model import run_analysis
from ..core.vehicle import CancelledError


class AnalysisWorker(QThread):
    stage = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str, str)        # user message, technical details
    cancelled = Signal()

    def __init__(self, params, options, parent=None):
        super().__init__(parent)
        self.params = params
        self.options = options
        self._cancel = False

    def request_cancel(self):
        self._cancel = True

    def run(self):
        try:
            res = run_analysis(self.params, self.options, progress=self.stage.emit,
                               cancel=lambda: self._cancel)
        except CancelledError:
            self.cancelled.emit()
            return
        except Exception as e:  # noqa: BLE001 - reported to the user with details
            msg = str(e) or e.__class__.__name__
            if "toggle" in msg.lower() or "nan" in msg.lower():
                msg = ("The calculation could not be completed with these inputs: " + msg)
            self.failed.emit(msg, traceback.format_exc())
            return
        if self._cancel:
            self.cancelled.emit()
            return
        self.succeeded.emit(res)


class BatchWorker(QThread):
    """Runs several analyses in sequence (parameter study, case recalculation).

    progress(i, n) reports the run that is starting, item(i, result_or_None, error_text)
    reports each finished run. A failed run is reported, never dropped."""
    progress = Signal(int, int)
    item = Signal(int, object, str)
    done = Signal(bool)              # True if cancelled

    def __init__(self, jobs, parent=None):
        super().__init__(parent)
        self.jobs = list(jobs)       # [(params, options)]
        self._cancel = False

    def request_cancel(self):
        self._cancel = True

    def run(self):
        n = len(self.jobs)
        for i, (params, options) in enumerate(self.jobs):
            if self._cancel:
                break
            self.progress.emit(i + 1, n)
            try:
                res = run_analysis(params, options, cancel=lambda: self._cancel)
            except CancelledError:
                break
            except Exception as e:  # noqa: BLE001 - shown in the study table
                self.item.emit(i, None, str(e) or e.__class__.__name__)
                continue
            self.item.emit(i, res, "")
        self.done.emit(self._cancel)
