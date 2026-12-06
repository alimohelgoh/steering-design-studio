"""Persistent application options and the recent-projects list."""
from __future__ import annotations

import json
import os

from PySide6.QtCore import QSettings, QStandardPaths


def _documents() -> str:
    d = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    return d or os.path.expanduser("~")


class AppSettings:
    DEFAULTS = {
        "show_intro": True,
        "results_after_run": True,
        "recent_max": 10,
        "export_dpi": 200,
        "project_dir": "",
        "export_dir": "",
        "plot_style": "publication",     # publication | colour
        "plot_aspect": "1:1",            # 1:1 | 3:4 | fill
        "autosave_min": 5,               # 0 disables autosave
        "report_org": "",
        "report_author": "",
        "report_logo": "",
    }

    ASPECTS = {"1:1": 1.0, "3:4": 0.75, "fill": None}

    def plot_style(self, watermark: str = ""):
        from ..visualization.style import PlotStyle
        mode = self.get("plot_style")
        return PlotStyle(mode=mode if mode in ("publication", "colour") else "publication",
                         aspect=self.ASPECTS.get(self.get("plot_aspect"), 1.0),
                         watermark=watermark)

    def __init__(self):
        self.qs = QSettings()

    # ------------------------------------------------------------ options
    def get(self, key):
        d = self.DEFAULTS[key]
        v = self.qs.value(f"options/{key}", d)
        if isinstance(d, bool):
            return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes")
        if isinstance(d, int):
            try:
                return int(v)
            except (TypeError, ValueError):
                return d
        return str(v) if v is not None else d

    def set(self, key, value):
        self.qs.setValue(f"options/{key}", value)

    def project_dir(self):
        return self.get("project_dir") or _documents()

    def export_dir(self):
        return self.get("export_dir") or _documents()

    # ------------------------------------------------------------- recent
    def recent(self) -> list[dict]:
        try:
            items = json.loads(self.qs.value("recent/items", "[]"))
        except (TypeError, ValueError):
            items = []
        items = [i for i in items if isinstance(i, dict) and "path" in i]
        return sorted(items, key=lambda i: not i.get("pinned", False))

    def _store(self, items):
        self.qs.setValue("recent/items", json.dumps(items))

    def add_recent(self, path: str):
        path = os.path.abspath(path)
        items = self.recent()
        old = next((i for i in items if os.path.normcase(i["path"]) == os.path.normcase(path)), None)
        pinned = bool(old and old.get("pinned"))
        items = [i for i in items if i is not old]
        items.insert(0, {"path": path, "pinned": pinned})
        pins = [i for i in items if i.get("pinned")]
        rest = [i for i in items if not i.get("pinned")][: max(1, self.get("recent_max"))]
        self._store(pins + rest)

    def toggle_pin(self, path: str):
        items = self.recent()
        for i in items:
            if i["path"] == path:
                i["pinned"] = not i.get("pinned", False)
        self._store(items)

    def remove_recent(self, path: str):
        self._store([i for i in self.recent() if i["path"] != path])

    def clear_recent(self):
        self._store([i for i in self.recent() if i.get("pinned")])
