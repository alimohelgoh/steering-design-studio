"""File import/export: configurations (JSON), CSV, Excel, PNG, PDF, TXT.

Numbers are written at full double precision (17 significant digits in
text formats, native doubles in Excel); display rounding is never applied
to exported data.
"""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import os

import numpy as np

from .. import __version__
from ..core.model import AnalysisOptions
from ..core.params import TYRE_COEFFS, default_params
from ..results.summary import ASSUMPTIONS, headline, input_rows, num, sections, statement
from ..visualization.plots import PLOTS, build_figure, figure_number, legend_text
from ..visualization.style import PlotStyle

CONFIG_FORMAT = "steering-design-studio/config"
CONFIG_VERSION = 1


class ConfigError(ValueError):
    pass


# ------------------------------------------------------------ configuration
def _jsonable(x):
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


def config_json(P_primary: dict, options: AnalysisOptions, **extra) -> str:
    """Project / configuration document as JSON text."""
    doc = {"format": CONFIG_FORMAT, "version": CONFIG_VERSION, "app_version": __version__,
           "units": "SI (m, kg, N, s, rad); *_deg fields in degrees",
           "params": _jsonable(P_primary),
           "options": {"do_optimise": options.do_optimise, "sine_amp_deg": options.sine_amp_deg,
                       "sine_freq": options.sine_freq, "sine_tEnd": options.sine_tEnd}}
    doc.update(extra)
    return json.dumps(doc, indent=2)


def save_config(path: str, P_primary: dict, options: AnalysisOptions, **extra) -> None:
    """Write a project file (.sdsp) or configuration (.json); same JSON format."""
    text = config_json(P_primary, options, **extra)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def load_config(path: str) -> tuple[dict, AnalysisOptions]:
    """Read a configuration. Unknown keys are ignored, missing keys keep defaults.
    Only data is read; nothing in the file is executed."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"The file could not be read as a configuration: {e}") from e
    if not isinstance(doc, dict) or doc.get("format") != CONFIG_FORMAT:
        raise ConfigError("This file is not a Steering Design Studio configuration.")
    base = default_params()
    _merge_params(base, doc.get("params", {}))
    o = doc.get("options", {})
    d = AnalysisOptions()
    opts = AnalysisOptions(
        do_optimise=bool(o.get("do_optimise", d.do_optimise)),
        sine_amp_deg=float(o.get("sine_amp_deg", d.sine_amp_deg)),
        sine_freq=float(o.get("sine_freq", d.sine_freq)),
        sine_tEnd=float(o.get("sine_tEnd", d.sine_tEnd)))
    return base, opts


def _merge_params(base: dict, src: dict) -> None:
    if not isinstance(src, dict):
        raise ConfigError("The parameter block has the wrong type.")

    def merge(dst, s, path=""):
        for k, v in dst.items():
            if k not in s:
                continue
            if isinstance(v, dict):
                if not isinstance(s[k], dict):
                    raise ConfigError(f"Entry '{path + k}' has the wrong type.")
                merge(v, s[k], path + k + ".")
            elif isinstance(v, bool):
                dst[k] = bool(s[k])
            elif isinstance(v, (int, float)):
                if not isinstance(s[k], (int, float)) or isinstance(s[k], bool):
                    raise ConfigError(f"Entry '{path + k}' must be a number.")
                dst[k] = float(s[k])
            else:
                dst[k] = str(s[k])
        # tyre files may carry extra MF keys; keep numeric ones
        if path.startswith("tyre"):
            for k, v in s.items():
                if k not in dst and isinstance(v, (int, float)) and not isinstance(v, bool):
                    dst[k] = float(v)

    merge(base, src)


def load_extras(path: str) -> dict:
    """Project information and stored cases (absent in plain configurations)."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"The file could not be read as a configuration: {e}") from e
    meta = doc.get("meta", {}) if isinstance(doc.get("meta"), dict) else {}
    meta = {k: str(meta.get(k, "")) for k in ("title", "author", "revision", "notes")}
    cases = []
    for c in doc.get("cases", []) if isinstance(doc.get("cases"), list) else []:
        if not isinstance(c, dict) or "params" not in c:
            continue
        base = default_params()
        try:
            _merge_params(base, c["params"])
        except ConfigError:
            continue
        o = c.get("options", {})
        d = AnalysisOptions()
        cases.append({"name": str(c.get("name", "Case")), "params": base,
                      "options": {"do_optimise": bool(o.get("do_optimise", d.do_optimise)),
                                  "sine_amp_deg": float(o.get("sine_amp_deg", d.sine_amp_deg)),
                                  "sine_freq": float(o.get("sine_freq", d.sine_freq)),
                                  "sine_tEnd": float(o.get("sine_tEnd", d.sine_tEnd))},
                      "values": {k: (bool(v) if k == "pass" else float(v))
                                 for k, v in c.get("values", {}).items()
                                 if isinstance(v, (int, float, bool))},
                      "timestamp": str(c.get("timestamp", "")), "show": bool(c.get("show", True))})
    return {"meta": meta, "cases": cases}


# ---------------------------------------------------------------- tables
DEG = "\u00b0"
NM = "N\u00b7m"


def _series_table(R) -> tuple[list[str], np.ndarray]:
    cols = [
        ("Time (s)", R["t"]), (f"Steering-wheel angle ({DEG})", np.degrees(R["theta"])),
        ("Rack displacement (m)", R["u"]),
        (f"Steer angle, front left ({DEG})", np.degrees(R["delta"][:, 0])),
        (f"Steer angle, front right ({DEG})", np.degrees(R["delta"][:, 1])),
        (f"Slip angle, front left ({DEG})", np.degrees(R["alpha"][:, 0])),
        (f"Slip angle, front right ({DEG})", np.degrees(R["alpha"][:, 1])),
        (f"Slip angle, rear left ({DEG})", np.degrees(R["alpha"][:, 2])),
        (f"Slip angle, rear right ({DEG})", np.degrees(R["alpha"][:, 3])),
        ("Wheel load, front left (N)", R["Fz"][:, 0]), ("Wheel load, front right (N)", R["Fz"][:, 1]),
        ("Wheel load, rear left (N)", R["Fz"][:, 2]), ("Wheel load, rear right (N)", R["Fz"][:, 3]),
        ("Lateral force, front left (N)", R["Fy"][:, 0]), ("Lateral force, front right (N)", R["Fy"][:, 1]),
        ("Lateral force, rear left (N)", R["Fy"][:, 2]), ("Lateral force, rear right (N)", R["Fy"][:, 3]),
        ("Longitudinal force, front left (N)", R["Fx"][:, 0]), ("Longitudinal force, front right (N)", R["Fx"][:, 1]),
        (f"Tyre aligning torque, front left ({NM})", R["Mz"][:, 0]),
        (f"Tyre aligning torque, front right ({NM})", R["Mz"][:, 1]),
        ("Lateral acceleration (m/s\u00b2)", R["ay"]), ("Lateral velocity (m/s)", R["vy"]),
        ("Yaw rate (rad/s)", R["r"]),
        (f"Kingpin moment, left ({NM})", R["ML"]["Z"]), (f"Kingpin moment, right ({NM})", R["MR"]["Z"]),
        ("Tie-rod force, left (N)", R["S"]["TL"]), ("Tie-rod force, right (N)", R["S"]["TR"]),
        ("Rack force from left wheel (N)", R["S"]["FrL"]), ("Rack force from right wheel (N)", R["S"]["FrR"]),
        ("Total rack force (N)", R["S"]["Frack"]), (f"Steering-wheel torque ({NM})", R["S"]["Tsw"]),
    ]
    return [c[0] for c in cols], np.column_stack([c[1] for c in cols])


def _kin_table(A) -> tuple[list[str], np.ndarray]:
    cols = [(f"Steering-wheel angle ({DEG})", A["theta_deg"]), (f"Inner wheel angle ({DEG})", A["inner_deg"]),
            (f"Outer wheel angle ({DEG})", A["outer_deg"]), (f"Ideal Ackermann inner angle ({DEG})", A["innerAck_deg"]),
            ("Ackermann (%)", A["pctAck"]), ("Steering ratio", A["ratio"]),
            ("Outer turning radius (m)", A["Rout"])]
    return [c[0] for c in cols], np.column_stack([c[1] for c in cols])


def _summary_flat(res):
    rows = [("Key result", headline(res)["primary"])]
    for title, rs in sections(res):
        rows += [(title, r) for r in rs]
    return rows


def _fmt17(v):
    if isinstance(v, str):
        return v
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "NaN"
    return repr(float(v))


def _check(r):
    return {"pass": "Pass", "fail": "Fail"}.get(r.status, "")


# ------------------------------------------------------------------ exports
def export_csv(folder: str, res) -> list[str]:
    """UTF-8 with BOM so Excel shows the degree sign and the middle dot correctly."""
    os.makedirs(folder, exist_ok=True)
    written = []
    for name, (hdr, data) in (("manoeuvre_time_history.csv", _series_table(res.R)),
                              ("sine_check_time_history.csv", _series_table(res.R2)),
                              ("kinematics_study.csv", _kin_table(res.A))):
        p = os.path.join(folder, name)
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(hdr)
            for row in data:
                w.writerow([_fmt17(v) for v in row])
        written.append(p)
    p = os.path.join(folder, "results_summary.csv")
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["Section", "Quantity", "Value", "Unit", "Check", "Note"])
        for sec, r in _summary_flat(res):
            w.writerow([sec, r.plain_name(), _fmt17(r.value), r.unit, _check(r), r.note])
    written.append(p)
    p = os.path.join(folder, "inputs.csv")
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["Group", "Parameter", "Value", "Unit"])
        for g, n, v, u in input_rows(res.inputs, res.options):
            w.writerow([g, n, v.replace("\u2212", "-").replace("\u202f", ""), u])
    written.append(p)
    return written


def _rich(html_sym: str):
    """openpyxl rich text for '<i>F</i><sub>r</sub>'."""
    import re
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    parts = []
    for m in re.finditer(r"<i>(.*?)</i>|<sub>(.*?)</sub>|([^<]+)", html_sym):
        if m.group(1) is not None:
            parts.append(TextBlock(InlineFont(i=True), m.group(1)))
        elif m.group(2) is not None:
            parts.append(TextBlock(InlineFont(vertAlign="subscript"), m.group(2)))
        else:
            parts.append(m.group(3))
    return CellRichText(*parts)


def export_xlsx(path: str, res, report: dict | None = None) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    thick, thin = Side(style="medium", color="1A1A1A"), Side(style="thin", color="1A1A1A")
    head_font = Font(bold=True)

    def header(ws, cols, row=1):
        for i, c in enumerate(cols, 1):
            cell = ws.cell(row=row, column=i, value=c)
            cell.font = head_font
            cell.border = Border(top=thick, bottom=thin)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.freeze_panes = f"A{row + 1}"

    def put(ws, values, gap=0):
        """Write a row below the last used row (ws.append ignores cells set directly)."""
        r = ws.max_row + 1 + gap
        for i, v in enumerate(values, 1):
            ws.cell(row=r, column=i, value=v)

    def close(ws, ncols):
        r = ws.max_row
        for i in range(1, ncols + 1):
            c = ws.cell(row=r, column=i)
            c.border = Border(bottom=thick, top=c.border.top)

    ws = wb.active
    ws.title = "Results"
    ws["A1"] = "Steering System Design Report"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = statement(res)
    ws["A3"] = f"Calculated {res.timestamp}" + (f", {report['org']}" if report and report.get("org") else "")
    header(ws, ["Section", "Quantity", "Symbol", "Value", "Unit", "Check", "Note"], row=5)
    for sec, r in _summary_flat(res):
        v = r.value if not (isinstance(r.value, float) and (math.isnan(r.value) or math.isinf(r.value))) else str(r.value)
        put(ws, [sec, r.name, _rich(r.sym) if r.sym else "", v, r.unit, _check(r), r.note])
        ws.cell(row=ws.max_row, column=4).number_format = "0.00" if r.fmt.endswith("2f") else (
            "0.0" if r.fmt.endswith("1f") else ("0" if r.fmt.endswith("0f") else "0.000"))
    close(ws, 7)
    put(ws, ["Verdict", "Pass" if res.overall_pass else "Fail"], gap=1)
    for w, col in zip((44, 44, 10, 12, 8, 8, 30), "ABCDEFG"):
        ws.column_dimensions[col].width = w

    ws = wb.create_sheet("Inputs")
    header(ws, ["Group", "Parameter", "Value", "Unit"])
    for g, n, v, u in input_rows(res.inputs, res.options):
        try:
            v = float(v.replace("\u2212", "-").replace("\u202f", ""))
        except ValueError:
            pass
        put(ws, [g, n, v, u])
    close(ws, 4)
    for w, col in zip((24, 40, 30, 10), "ABCD"):
        ws.column_dimensions[col].width = w

    ws = wb.create_sheet("Tyre coefficients")
    header(ws, ["Coefficient", "Front", "Rear"])
    for c in TYRE_COEFFS:
        put(ws, [c, res.inputs["tyreFront"][c], res.inputs["tyreRear"][c]])
    close(ws, 3)

    for title, (hdr, data) in (("Manoeuvre", _series_table(res.R)),
                               ("Sine check", _series_table(res.R2)),
                               ("Kinematics", _kin_table(res.A))):
        ws = wb.create_sheet(title)
        header(ws, hdr)
        ws.row_dimensions[1].height = 32
        for row in data:
            put(ws, [None if (isinstance(v, float) and math.isnan(v)) else
                       (str(v) if isinstance(v, float) and math.isinf(v) else float(v)) for v in row])
        close(ws, len(hdr))
        for i in range(1, len(hdr) + 1):
            ws.column_dimensions[get_column_letter(i)].width = 18
    if report:
        wb.properties.creator = report.get("author") or "Steering Design Studio"
        wb.properties.title = "Steering System Design Report"
    wb.save(path)


def export_pngs(folder: str, res, dpi: int = 200, style: PlotStyle | None = None) -> list[str]:
    """One PNG per figure plus figure_legends.txt (book: the legend sits below the figure)."""
    os.makedirs(folder, exist_ok=True)
    out, legends = [], []
    for spec in PLOTS:
        fig, title, msg = build_figure(spec, res, size=(5.0, 4.6), dpi=dpi, style=style)
        n = figure_number(spec)
        p = os.path.join(folder, f"figure_{n:02d}_{spec.id}.png")
        fig.savefig(p, dpi=dpi, facecolor="white")
        out.append(p)
        legends.append(legend_text(spec, title, msg))
    p = os.path.join(folder, "figure_legends.txt")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n\n".join(legends) + "\n")
    return out


def summary_text(res) -> str:
    """Plain-text summary with the same tables as the Results page."""
    lines = ["Steering System Design Report", f"Calculated {res.timestamp}", "", statement(res), ""]
    for k, (title, rows) in enumerate(sections(res), 1):
        lines.append(f"Table {k}  {title}")
        w = max(len(r.plain_name()) for r in rows)
        vw = max(len(r.display()) for r in rows)
        rule = "=" * (w + vw + 22)
        lines += [rule, f"{'Quantity'.ljust(w)}  {'Value'.rjust(vw)}  {'Unit':<6}  Check", "-" * len(rule)]
        for r in rows:
            lines.append(f"{r.plain_name().ljust(w)}  {r.display().rjust(vw)}  {r.unit:<6}  {_check(r)}".rstrip())
        lines += [rule, ""]
    lines.append(f"Verdict: {'Pass' if res.overall_pass else 'Fail'}")
    if res.warnings:
        lines += ["", "Model warnings"] + [f"  {w}" for w in res.warnings]
    return "\n".join(lines) + "\n"


def export_txt(path: str, res) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(summary_text(res))


# --------------------------------------------------------------------- PDF
def _pdf_fonts():
    """Register a Unicode TrueType font (minus sign, degree, Greek). Arial on Windows,
    otherwise the DejaVu Sans shipped with Matplotlib."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.fonts import addMapping
    if "Body" in pdfmetrics.getRegisteredFontNames():
        return
    win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    import matplotlib
    mpl = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    sets = [(os.path.join(win, "arial.ttf"), os.path.join(win, "arialbd.ttf"),
             os.path.join(win, "ariali.ttf"), os.path.join(win, "arialbi.ttf")),
            (os.path.join(mpl, "DejaVuSans.ttf"), os.path.join(mpl, "DejaVuSans-Bold.ttf"),
             os.path.join(mpl, "DejaVuSans-Oblique.ttf"), os.path.join(mpl, "DejaVuSans-BoldOblique.ttf"))]
    for fs in sets:
        if all(os.path.exists(f) for f in fs):
            for name, f in zip(("Body", "Body-Bold", "Body-Italic", "Body-BoldItalic"), fs):
                pdfmetrics.registerFont(TTFont(name, f))
            addMapping("Body", 0, 0, "Body")
            addMapping("Body", 1, 0, "Body-Bold")
            addMapping("Body", 0, 1, "Body-Italic")
            addMapping("Body", 1, 1, "Body-BoldItalic")
            return
    raise RuntimeError("No Unicode font was found for the PDF report.")


def export_pdf(path: str, res, style: PlotStyle | None = None, report: dict | None = None) -> None:
    """Design report. Tables: numbered title above, three rules. Figures: numbered legend below."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)

    _pdf_fonts()
    report = report or {}
    style = style or PlotStyle()
    ink = colors.HexColor("#1A1A1A")
    muted = colors.HexColor("#555555")
    ok_c = colors.HexColor("#0F7B3E")
    bad_c = colors.HexColor("#B42318")
    F, FB = "Body", "Body-Bold"

    h1 = ParagraphStyle("h1", fontName=FB, fontSize=17, leading=21, textColor=ink, alignment=TA_LEFT, spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName=FB, fontSize=11.5, leading=14, textColor=ink, spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("b", fontName=F, fontSize=9, leading=12, textColor=ink)
    lead = ParagraphStyle("lead", parent=body, fontSize=10, leading=14, spaceAfter=6)
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=10.5)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=muted, leading=10)
    ttl = ParagraphStyle("tt", parent=body, fontSize=9, leading=12, spaceBefore=10, spaceAfter=3)
    legend = ParagraphStyle("lg", parent=body, fontSize=8.5, leading=11, spaceBefore=2, spaceAfter=10)

    def book_table(data, widths, right_cols=(), status_col=None):
        t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        st = [("FONT", (0, 0), (-1, 0), FB, 8.5), ("FONT", (0, 1), (-1, -1), F, 8.5),
              ("TEXTCOLOR", (0, 0), (-1, -1), ink),
              ("LINEABOVE", (0, 0), (-1, 0), 1.0, ink), ("LINEBELOW", (0, 0), (-1, 0), 0.5, ink),
              ("LINEBELOW", (0, -1), (-1, -1), 1.0, ink),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
              ("RIGHTPADDING", (0, 0), (-1, -1), 8),
              ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
        for c in right_cols:
            st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
        if status_col is not None:
            for i, row in enumerate(data[1:], 1):
                if row[status_col] in ("Pass", "Fail"):
                    st.append(("TEXTCOLOR", (status_col, i), (status_col, i), ok_c if row[status_col] == "Pass" else bad_c))
                    st.append(("FONT", (status_col, i), (status_col, i), FB, 8.5))
        t.setStyle(TableStyle(st))
        return t

    wm = report.get("stamp", "")

    def page(canvas, doc):
        canvas.saveState()
        canvas.setFont(F, 7.5)
        canvas.setFillColor(muted)
        left = report.get("org") or "Steering Design Studio"
        canvas.drawString(18 * mm, 10 * mm, f"{left}    Calculated {res.timestamp}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(colors.HexColor("#BBBBBB"))
        canvas.setLineWidth(0.4)
        canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
        canvas.restoreState()

    class Doc(SimpleDocTemplate):
        def afterPage(self):                       # drawn on top, so figures cannot hide it
            if not wm:
                return
            c = self.canv
            c.saveState()
            c.setFont(FB, 44)
            c.setFillColor(colors.Color(0.55, 0.55, 0.55, alpha=0.16))
            c.translate(A4[0] / 2, A4[1] / 2)
            c.rotate(45)
            c.drawCentredString(0, 0, wm)
            c.restoreState()

    story = []
    logo = report.get("logo")
    if logo and os.path.isfile(logo):
        try:
            from reportlab.lib.utils import ImageReader
            iw, ih = ImageReader(logo).getSize()
            hgt = 14 * mm
            story.append(Image(logo, width=hgt * iw / ih, height=hgt, hAlign="LEFT"))
            story.append(Spacer(1, 4))
        except Exception:  # noqa: BLE001  unreadable logo: report without it
            pass
    story.append(Paragraph(report.get("title") or "Steering System Design Report", h1))
    meta = [f"Calculated {res.timestamp}"]
    if report.get("author"):
        meta.append(f"Prepared by {report['author']}")
    if report.get("org"):
        meta.append(report["org"])
    if report.get("project"):
        meta.insert(0, f"Project {report['project']}")
    story.append(Paragraph(".  ".join(meta) + ".", small))
    story.append(Spacer(1, 8))
    story.append(Paragraph(statement(res), lead))

    hl = headline(res)
    kp = [hl["primary"]] + hl["secondary"]
    data = [["Key result", "Value", "Unit", "Check"]] + [[r.name, r.display(), r.unit, _check(r)] for r in kp]
    data.append(["Verdict", "", "", "Pass" if res.overall_pass else "Fail"])
    story.append(KeepTogether([Paragraph("<b>Table 1</b>&nbsp;&nbsp;Key results", ttl),
                               book_table(data, [80 * mm, 26 * mm, 18 * mm, 20 * mm], (1,), 3)]))

    for k, (title, rows) in enumerate(sections(res), 2):
        data = [["Quantity", "Value", "Unit", "Check", "Note"]]
        for r in rows:
            data.append([Paragraph(r.html_name(), cell), r.display(), r.unit, _check(r), Paragraph(r.note, small)])
        story.append(KeepTogether([Paragraph(f"<b>Table {k}</b>&nbsp;&nbsp;{title}", ttl),
                                   book_table(data, [80 * mm, 22 * mm, 14 * mm, 14 * mm, 44 * mm], (1,), 3)]))
    ntab = len(sections(res)) + 2

    if res.warnings:
        story.append(Paragraph("Model warnings", h2))
        for wtxt in res.warnings:
            story.append(Paragraph(wtxt, body))
    story.append(Paragraph("Assumptions", h2))
    for a in ASSUMPTIONS:
        story.append(Paragraph(a, body, bulletText="\u2022"))

    story.append(PageBreak())
    story.append(Paragraph("Input parameters", h2))
    data = [["Group", "Parameter", "Value", "Unit"]]
    for g, n, v, u in input_rows(res.inputs, res.options):
        data.append([g, Paragraph(n, cell), Paragraph(v, cell), u])
    story.append(Paragraph(f"<b>Table {ntab}</b>&nbsp;&nbsp;Input parameters", ttl))
    story.append(book_table(data, [36 * mm, 72 * mm, 48 * mm, 18 * mm]))

    story.append(PageBreak())
    story.append(Paragraph("Figures", h2))
    cells = []
    for spec in PLOTS:
        fig, title, msg = build_figure(spec, res, size=(3.4, 3.2), dpi=170, style=style)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=170, facecolor="white")
        buf.seek(0)
        w = 84 * mm
        cells.append([Image(buf, width=w, height=w * 3.2 / 3.4),
                      Paragraph(f"<b>Figure {figure_number(spec)}.</b> {title}. {msg}", legend)])
    grid = []
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2] + ([["", ""]] if len(cells[i:i + 2]) == 1 else [])
        grid.append(Table([[pair[0][0], pair[1][0]], [pair[0][1], pair[1][1]]],
                          colWidths=[87 * mm, 87 * mm],
                          style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                            ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                            ("RIGHTPADDING", (0, 0), (-1, -1), 6)])))
    story += grid

    doc = Doc(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=18 * mm,
                            title=report.get("title") or "Steering System Design Report",
                            author=report.get("author") or "Steering Design Studio")
    doc.build(story, onFirstPage=page, onLaterPages=page)
