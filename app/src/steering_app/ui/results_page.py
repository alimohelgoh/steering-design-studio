"""Results view: key results strip, a one-sentence statement and numbered tables."""
from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QTextBrowser, QVBoxLayout, QWidget

from ..results.summary import headline, sections, statement
from . import theme
from .widgets import InfoBar

TABLE_CSS = """
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10pt; color: #1A1A1A; }
p.statement { font-size: 10.5pt; margin: 2px 0 14px 0; }
p.tt { margin: 18px 0 4px 0; }
table.book { border-collapse: collapse; margin-bottom: 4px; }
th { font-weight: 600; text-align: left; padding: 3px 14px 3px 0;
     border-top: 1.5px solid #1A1A1A; border-bottom: 0.8px solid #1A1A1A; }
th.n, td.n { text-align: right; }
td { padding: 2px 14px 2px 0; }
tr.last td { border-bottom: 1.5px solid #1A1A1A; }
td.u, td.note { color: #555555; }
td.pass { color: %OK%; font-weight: 600; }
td.fail { color: %BAD%; font-weight: 600; }
"""


def tables_html(res, number_from: int = 1) -> str:
    """Book-style tables: numbered title above, three horizontal rules, numbers right aligned."""
    out = [f"<p class='statement'>{html.escape(statement(res))}</p>"]
    for k, (title, rows) in enumerate(sections(res)):
        if k:
            out.append("<p style='margin:0'>&nbsp;</p>")
        out.append(f"<p class='tt'><b>Table {number_from + k}</b>&nbsp;&nbsp;{html.escape(title)}</p>")
        out.append("<table class='book' cellspacing='0' width='100%'>"
                   "<tr><th width='52%'>Quantity</th><th class='n' width='12%'>Value</th>"
                   "<th width='9%'>Unit</th><th width='8%'>Check</th><th>Note</th></tr>")
        for j, r in enumerate(rows):
            last = " class='last'" if j == len(rows) - 1 else ""
            name = html.escape(r.name) + (f", {r.sym}" if r.sym else "")
            chk = {"pass": "Pass", "fail": "Fail"}.get(r.status, "")
            out.append(f"<tr{last}><td>{name}</td><td class='n'>{html.escape(r.display())}</td>"
                       f"<td class='u'>{html.escape(r.unit)}</td><td class='{r.status or ''}'>{chk}</td>"
                       f"<td class='note'>{html.escape(r.note)}</td></tr>")
        out.append("</table>")
    return "".join(out)


class ResultsPage(QWidget):
    run_now = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.stale = InfoBar()
        lay.addWidget(self.stale)

        self.empty = QLabel("No results. Run the analysis (F5).")
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty, 1)

        self.summary = QFrame()
        self.summary.setObjectName("KeyStrip")
        self.summary.setStyleSheet("QFrame#KeyStrip { background: white; border: 1px solid #D4D4D4; }")
        sg = QGridLayout(self.summary)
        sg.setContentsMargins(14, 10, 14, 10)
        sg.setHorizontalSpacing(26)
        sg.setVerticalSpacing(2)
        self.sum_cells = []
        for k in range(6):
            name = QLabel()
            name.setObjectName("Muted")
            val = QLabel()
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            f = val.font()
            f.setPointSizeF(14 if k == 0 else 12)
            f.setWeight(QFont.DemiBold)
            val.setFont(f)
            note = QLabel()
            note.setObjectName("Muted")
            sg.addWidget(name, 0, k)
            sg.addWidget(val, 1, k)
            sg.addWidget(note, 2, k)
            self.sum_cells.append((name, val, note))
        vn = QLabel("Verdict")
        vn.setObjectName("Muted")
        self.verdict = QLabel()
        vf = self.verdict.font()
        vf.setPointSizeF(14)
        vf.setWeight(QFont.Bold)
        self.verdict.setFont(vf)
        sg.addWidget(vn, 0, 6)
        sg.addWidget(self.verdict, 1, 6)
        sg.setColumnStretch(7, 1)
        lay.addWidget(self.summary)

        self.doc = QTextBrowser()
        self.doc.setObjectName("ResultsDoc")
        self.doc.setOpenLinks(False)
        self.doc.setStyleSheet("QTextBrowser#ResultsDoc { background: white; border: 1px solid #D4D4D4;"
                               " padding: 10px 18px; }")
        self.doc.document().setDefaultStyleSheet(
            TABLE_CSS.replace("%OK%", theme.OK).replace("%BAD%", theme.BAD))
        lay.addWidget(self.doc, 1)

        self.warn = InfoBar()
        lay.addWidget(self.warn)
        self._show(False)

    def _show(self, on):
        self.empty.setVisible(not on)
        for w in (self.summary, self.doc):
            w.setVisible(on)
        if not on:
            self.warn.hide()

    def clear(self):
        self.doc.clear()
        self._show(False)
        self.stale.hide()

    def show_result(self, res):
        self._show(True)
        hl = headline(res)
        for (name, val, note), r in zip(self.sum_cells, [hl["primary"]] + hl["secondary"]):
            name.setText(r.name)
            val.setText(r.with_unit())
            val.setToolTip(f"{r.value!r} {r.unit}")
            extra = {"pass": "Pass", "fail": "Fail"}.get(r.status, "")
            note.setText(", ".join(x for x in (r.note, extra) if x))
        ok = res.overall_pass
        self.verdict.setText("Pass" if ok else "Fail")
        self.verdict.setStyleSheet(f"color: {theme.OK if ok else theme.BAD};")
        bar = self.doc.verticalScrollBar().value()
        self.doc.setHtml(tables_html(res))
        self.doc.verticalScrollBar().setValue(bar)
        if res.warnings:
            self.warn.show_message("warn", "<br>".join(res.warnings))
        else:
            self.warn.hide()

    def set_stale(self, stale: bool, ts: str = ""):
        if stale:
            self.stale.show_message("warn", f"Inputs changed after the run of {ts}. These results "
                                    "belong to the previous inputs.", "Run again", self.run_now.emit)
        else:
            self.stale.hide()
