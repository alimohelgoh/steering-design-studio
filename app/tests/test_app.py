"""Automated tests.  Run:  python -m pytest -q tests

1. Numerical equivalence with the ORIGINAL MATLAB model (5 cases, ~520 checks)
2. Invariants from the MATLAB run_tests.m suite, re-checked on the port
3. Input validation (missing, invalid, out-of-domain, incompatible inputs)
4. Exports: contents match the model result at full precision; config round trip
"""
from __future__ import annotations

import copy
import csv
import json
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from equivalence import CASES, compare_case  # noqa: E402
from steering_app.config.schema import GROUPS, OPTION_FIELDS, format_display, get_value  # noqa: E402
from steering_app.core.kinematics import steering_kinematics, trapezoid_paper  # noqa: E402
from steering_app.core.kingpin import kingpin_moments, kingpin_moments_paper  # noqa: E402
from steering_app.core.loads import steering_loads, wheel_loads  # noqa: E402
from steering_app.core.model import AnalysisOptions, report_text, run_analysis  # noqa: E402
from steering_app.core.params import TYRE_COEFFS, default_params, derive_params, steering_params  # noqa: E402
from steering_app.core.tyre import mf_tyre_lateral, read_tir  # noqa: E402
from steering_app.core.params import tyre_default  # noqa: E402
from steering_app.export import exporters  # noqa: E402
from steering_app.validation.validators import validate_inputs  # noqa: E402


# ------------------------------------------------------------ 1 equivalence
@pytest.mark.parametrize("case", CASES)
def test_equivalence_with_matlab(case):
    rows = compare_case(case)
    bad = [r for r in rows if not r[3]]
    assert not bad, bad


# --------------------------------------------------------------- 2 invariants
@pytest.mark.parametrize("layout", ["rear", "front"])
def test_kinematics_matches_paper_closed_form(layout):
    P = default_params()
    P["steer"]["layout"] = layout
    P = derive_params(P)
    uu = np.linspace(-0.035, 0.035, 4001)
    K = steering_kinematics(P, uu)
    ok = ~np.isnan(K["dL"])
    order = np.argsort(K["dL"][ok])
    for phi in np.radians(np.arange(2, 21, 2)):
        ui = np.interp(-phi, K["dL"][ok][order], uu[ok][order])
        Ki = steering_kinematics(P, ui)
        assert abs(-Ki["dR"][0] - trapezoid_paper(P, phi)[0]) < np.radians(1e-6)


def test_mirror_symmetry():
    P = steering_params()
    u = np.linspace(-0.03, 0.03, 101)
    assert np.max(np.abs(steering_kinematics(P, u)["dL"] + steering_kinematics(P, -u)["dR"])) < 1e-12


def test_virtual_work_equals_rack_route():
    P = steering_params()
    th = np.radians(np.linspace(-120, 120, 61))
    h = 1e-6
    uf = lambda t: P["steer"]["rackSign"] * P["steer"]["rp"] * t  # noqa: E731
    K, Kp, Km = (steering_kinematics(P, uf(th + d)) for d in (0, h, -h))
    dL = (Kp["dL"] - Km["dL"]) / (2 * h)
    dR = (Kp["dR"] - Km["dR"]) / (2 * h)
    MzL = 40 * np.sin(3 * th) + 15
    MzR = -25 * np.cos(2 * th) + 5
    S = steering_loads(P, K, MzL, MzR)
    assert np.max(np.abs(S["Tsw"] + (MzL * dL + MzR * dR))) < 1e-5


def test_vertical_force_moment_closed_form():
    G = steering_params()["kpg"]
    M = kingpin_moments(G, "R", 0, 0, 0, 1000, 0)
    ref = 1000 * (G["rs"] * math.tan(G["upsilon"]) + G["n"] * math.tan(G["lambda"])) / \
        np.linalg.norm([math.tan(G["upsilon"]), math.tan(G["lambda"]), 1])
    assert abs(M["KP"][0] - ref) < 1e-9


def test_exact_vs_paper_straight_ahead():
    G = steering_params()["kpg"]
    o = np.array([[1.0, 1.0]])
    Mx = kingpin_moments(G, "R", 0, 150, -900, 800, 25)
    Mp = kingpin_moments_paper(G, 0, 0, 800 * o, 150 * o, 900 * o, 25 * o)
    assert abs(Mx["Z"][0] - Mp["d"]["Z"][0]) / abs(Mx["Z"][0]) < 0.03


def test_tyre_slope_and_loads_sum():
    T = tyre_default()
    d = 1e-6
    Ky = (mf_tyre_lateral(T, d, 1000)[0] - mf_tyre_lateral(T, -d, 1000)[0]) / (2 * d)
    _, _, out = mf_tyre_lateral(T, 0.0, 1000, return_out=True)
    assert abs(Ky - out["Ky"]) / out["Ky"] < 1e-5
    P = steering_params()
    Fz = wheel_loads(P, 0, 12, 15)
    assert abs(Fz.sum() - P["veh"]["m"] * P["veh"]["g"]) < 1e-9


def test_report_text_identical_to_matlab():
    """Text report vs the design_report.txt written by the original MATLAB code
    (default inputs); every line except the date must be identical."""
    res = run_analysis(default_params())
    py = [l for l in report_text(res).splitlines() if not l.startswith(" Date")]
    with open(os.path.join(HERE, "reference", "design_report_matlab.txt"), encoding="utf-8") as fh:
        ml = [l for l in fh.read().splitlines() if not l.startswith(" Date")]
    assert py == ml


# ---------------------------------------------------------------- 3 validation
def form_from_params(P, opts=AnalysisOptions()):
    texts, choices = {}, {}
    for g in GROUPS:
        for _, fl in g.sections:
            for f in fl:
                v = get_value(P, f.key)
                if f.kind == "choice":
                    choices[f.id] = v
                else:
                    texts[f.id] = format_display(f.unit.from_si(v))
    opt = {f.id: format_display(getattr(opts, f.key[1])) for f in OPTION_FIELDS}
    tyres = {"front": {c: format_display(P["tyreFront"][c]) for c in TYRE_COEFFS},
             "rear": {c: format_display(P["tyreRear"][c]) for c in TYRE_COEFFS},
             "front_meta": {"name": P["tyreFront"]["name"], "ISO_W_SIGN": False},
             "rear_meta": {"name": P["tyreRear"]["name"], "ISO_W_SIGN": False}}
    return texts, choices, tyres, opt


def test_defaults_round_trip_exactly_through_form():
    """Display-unit conversion must reproduce the model defaults bit-for-bit."""
    P = default_params()
    t, c, ty, o = form_from_params(P)
    vr = validate_inputs(t, c, ty, o, False)
    assert vr.ok, (vr.errors, vr.general)
    assert vr.params == P


@pytest.mark.parametrize("fid,text,frag", [
    ("veh.m", "", "Enter a value"),
    ("veh.m", "abc", "Enter a number"),
    ("veh.m", "-5", "greater than zero"),
    ("veh.wf", "120", "between 0 and 100"),
    ("kp.caster_deg", "0", "caster angle greater than 0"),
    ("kp.kpi_deg", "-2", "kingpin inclination greater than 0"),
    ("steer.eta", "0", "efficiency"),
    ("steer.Dp", "0", "pinion diameter"),
    ("design.outerMax_deg", "0.5", "above 1°"),
    ("man.dt", "0", "sample time greater than zero"),
])
def test_field_errors(fid, text, frag):
    t, c, ty, o = form_from_params(default_params())
    t[fid] = text
    vr = validate_inputs(t, c, ty, o, False)
    assert not vr.ok and fid in vr.errors and frag in vr.errors[fid], vr.errors


def test_inactive_field_not_validated():
    t, c, ty, o = form_from_params(default_params())
    t["veh.awdFront"] = "500"                       # RWD selected -> irrelevant
    assert validate_inputs(t, c, ty, o, False).ok
    c["veh.drive"] = "AWD"
    assert "veh.awdFront" in validate_inputs(t, c, ty, o, False).errors


def test_cross_field_checks():
    t, c, ty, o = form_from_params(default_params())
    t["str.tieRod.t"] = "9"                         # > D/2
    assert "str.tieRod.t" in validate_inputs(t, c, ty, o, False).errors
    t, c, ty, o = form_from_params(default_params())
    t["man.dt"] = "5"                               # > tEnd
    assert "man.dt" in validate_inputs(t, c, ty, o, False).errors
    t, c, ty, o = form_from_params(default_params())
    t["man.amp_deg"] = "-2000"                      # beyond linkage toggle
    vr = validate_inputs(t, c, ty, o, False)
    assert "man.amp_deg" in vr.errors and "toggle" in vr.errors["man.amp_deg"]


def test_tyre_errors():
    t, c, ty, o = form_from_params(default_params())
    ty["front"]["PDY1"] = "x"
    ty["rear"]["FNOMIN"] = "0"
    vr = validate_inputs(t, c, ty, o, False)
    assert ("front", "PDY1") in vr.tyre_errors and ("rear", "FNOMIN") in vr.tyre_errors


def test_comma_decimal_accepted():
    t, c, ty, o = form_from_params(default_params())
    t["man.dt"] = "0,005"
    vr = validate_inputs(t, c, ty, o, False)
    assert vr.ok and vr.params["man"]["dt"] == 0.005


# ------------------------------------------------------------------- 4 export
@pytest.fixture(scope="module")
def res():
    return run_analysis(default_params())


def test_csv_full_precision(res, tmp_path):
    files = exporters.export_csv(str(tmp_path), res)
    with open(files[0], encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    hdr = rows[0]
    col = hdr.index("Steering-wheel torque (N\u00b7m)")
    vals = np.array([float(r[col]) for r in rows[1:]])
    assert np.array_equal(vals, res.R["S"]["Tsw"])         # bit-identical
    with open(os.path.join(str(tmp_path), "results_summary.csv"), encoding="utf-8-sig") as fh:
        summ = list(csv.reader(fh))
    row = next(r for r in summ if r[1] == "Peak steering-wheel torque")
    assert float(row[2]) == res.C["Tsw_max"]


def test_xlsx_contents(res, tmp_path):
    from openpyxl import load_workbook
    p = str(tmp_path / "r.xlsx")
    exporters.export_xlsx(p, res)
    wb = load_workbook(p)
    assert {"Results", "Inputs", "Tyre coefficients", "Manoeuvre", "Sine check", "Kinematics"} <= set(wb.sheetnames)
    ws = wb["Manoeuvre"]
    hdr = [c.value for c in ws[1]]
    col = hdr.index("Total rack force (N)")
    vals = np.array([r[col] for r in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True)], float)
    # openpyxl serialises doubles with 16 significant digits (<= 1 ulp); CSV is bit-exact
    np.testing.assert_allclose(vals, res.R["S"]["Frack"], rtol=1e-15, atol=1e-12)


def test_pdf_and_png_and_txt(res, tmp_path):
    from pypdf import PdfReader
    p = str(tmp_path / "r.pdf")
    exporters.export_pdf(p, res)
    text = "".join(pg.extract_text() for pg in PdfReader(p).pages)
    assert "Steering System Design Report" in text and "13.06" in text and "Input parameters" in text
    assert "Table 1" in text and "Figure 20." in text
    for bad in ("paper", "exact", "eq 1", "[deg]"):
        assert bad not in text.lower().replace("planar projection", "")
    pngs = exporters.export_pngs(str(tmp_path / "png"), res, dpi=60)
    assert len(pngs) >= 19 and all(os.path.getsize(f) > 5000 for f in pngs)
    legends = open(tmp_path / "png" / "figure_legends.txt", encoding="utf-8").read()
    assert legends.startswith("Figure 1. ") and "Figure 20. " in legends
    exporters.export_txt(str(tmp_path / "r.txt"), res)
    txt = open(tmp_path / "r.txt", encoding="utf-8").read()
    assert "Table 1  Derived geometry" in txt and "13.06" in txt


def test_config_round_trip(tmp_path):
    P = default_params()
    P["steer"]["gamma_deg"] = 17.25
    P["tyreFront"]["PDY1"] = 1.7123456789012345
    opts = AnalysisOptions(do_optimise=True, sine_amp_deg=45.5, sine_freq=0.75, sine_tEnd=3.0)
    p = str(tmp_path / "c.json")
    exporters.save_config(p, P, opts)
    P2, o2 = exporters.load_config(p)
    assert P2 == P and o2 == opts


def test_config_rejects_foreign_or_bad_files(tmp_path):
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"hello": 1}))
    with pytest.raises(exporters.ConfigError):
        exporters.load_config(str(p))
    p.write_text("not json")
    with pytest.raises(exporters.ConfigError):
        exporters.load_config(str(p))
    p.write_text(json.dumps({"format": exporters.CONFIG_FORMAT, "params": {"veh": {"m": "heavy"}}}))
    with pytest.raises(exporters.ConfigError):
        exporters.load_config(str(p))


def test_read_tir_iso_sign(tmp_path):
    p = tmp_path / "t.tir"
    p.write_text("[MODEL]\nFITTYP = 6 $ comment\n[LATERAL_COEFFICIENTS]\nPKY1 = -45.5 $Ky\nPDY1 = 2.1\n"
                 "NAME = 'abc'\n")
    T = read_tir(str(p), tyre_default())
    assert T["ISO_W_SIGN"] and T["PKY1"] == -45.5 and T["PDY1"] == 2.1 and T["PCY1"] == 1.45
    Fy, _ = mf_tyre_lateral(T, 0.02, 1000)
    assert Fy > 0          # mapped to this model's sign convention


def test_options_change_results():
    r1 = run_analysis(default_params(), AnalysisOptions(do_optimise=True))
    assert abs(r1.P["steer"]["gamma_deg"] - r1.opt["gamma_deg"]) < 1e-12


# ------------------------------------------------------------- 6 licensing
import datetime as _dt  # noqa: E402

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from steering_app.licensing import core as lc  # noqa: E402


def _issue(priv, **kw):
    import json as _json
    payload = {"id": "T-1", "edition": "Professional", "name": "QA", "machine": "*",
               "issued": "2026-01-01", "expires": None}
    payload.update(kw)
    pb = lc.canonical(payload)
    return f"{lc.PREFIX}.{lc.b64e(pb)}.{lc.b64e(priv.sign(pb))}"


@pytest.fixture(scope="module")
def keypair():
    from cryptography.hazmat.primitives import serialization
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    return k, pub


def test_licence_valid_and_file_format(keypair):
    k, pub = keypair
    key = _issue(k)
    lic = lc.parse(lc.to_file_text(key), pub)
    assert lic.edition == "Professional" and lic.machine == "*"
    lc.check(lic, _dt.date(2026, 6, 1), "AAAA-BBBB-CCCC-DDDD")


def test_licence_tampered_rejected(keypair):
    k, pub = keypair
    key = _issue(k, edition="Trial")
    head, payload, sig = key.split(".")
    forged = lc.b64e(lc.canonical({"id": "T-1", "edition": "Professional", "name": "QA", "machine": "*",
                                   "issued": "2026-01-01", "expires": None}))
    with pytest.raises(lc.LicenseError):
        lc.parse(f"{head}.{forged}.{sig}", pub)


def test_licence_other_vendor_key_rejected(keypair):
    other = Ed25519PrivateKey.generate()
    with pytest.raises(lc.LicenseError):
        lc.parse(_issue(other), keypair[1])


def test_licence_expiry_and_machine(keypair):
    k, pub = keypair
    lic = lc.parse(_issue(k, expires="2026-03-01", machine="AAAA-BBBB-CCCC-DDDD"), pub)
    lc.check(lic, _dt.date(2026, 2, 28), "AAAA-BBBB-CCCC-DDDD")
    with pytest.raises(lc.LicenseError):
        lc.check(lic, _dt.date(2026, 3, 2), "AAAA-BBBB-CCCC-DDDD")
    with pytest.raises(lc.LicenseError):
        lc.check(lic, _dt.date(2026, 2, 28), "ZZZZ-ZZZZ-ZZZZ-ZZZZ")


def test_machine_id_stable_format():
    a, b = lc.machine_id(), lc.machine_id()
    assert a == b and len(a) == 19 and a.count("-") == 3


# ---------------------------------------------------------- 7 presentation
def test_numbers_book_style():
    from steering_app.results.summary import num
    assert num(-12.5, ".1f") == "−12.5"
    assert num(25137.0, ".0f") == "25 137"
    assert num(1305.8, ".0f") == "1306"
    assert num(-0.0001, ".2f") == "0.00"


def test_no_internal_wording_in_results(res):
    from steering_app.results.summary import sections, statement
    text = statement(res) + " ".join(t + " ".join(r.plain_name() + r.note for r in rs) for t, rs in sections(res))
    for bad in ("paper", "exact", "(eq", "deg"):
        assert bad not in text.lower()


def test_symbols_italic_subscripts_upright():
    from steering_app.config.schema import italic_symbol
    assert italic_symbol("C<sub>L</sub>A") == "<i>C</i><sub>L</sub><i>A</i>"
    assert italic_symbol("SF<sub>min</sub>") == "SF<sub>min</sub>"


def test_ackermann_target_entered_in_percent():
    from steering_app.config.schema import field_by_id
    f = field_by_id("design.ackermannTarget")
    assert f.unit.from_si(100.0) == 100.0 and f.unit.to_si("100") == 100.0


def test_every_figure_has_numbered_legend(res):
    from steering_app.visualization.plots import PLOTS, build_figure, legend_text
    for spec in PLOTS:
        fig, title, msg = build_figure(spec, res, size=(3, 3), dpi=40)
        leg = legend_text(spec, title, msg)
        assert leg.startswith("Figure ") and msg and "paper" not in leg.lower() and "exact" not in leg.lower()
        ax = fig.axes[0]
        assert ax.get_legend() is None                      # direct labels, no legend box
        assert not any(gl.get_visible() for gl in ax.get_xgridlines())


# ------------------------------------------------------------- 8 projects
def test_project_extras_round_trip(res, tmp_path):
    from steering_app.results.summary import key_values
    p = str(tmp_path / "p.sdsp")
    case = {"name": "Base", "params": res.inputs, "options": {"do_optimise": False, "sine_amp_deg": 60.0,
            "sine_freq": 0.5, "sine_tEnd": 4.0}, "values": key_values(res), "timestamp": res.timestamp}
    exporters.save_config(p, res.inputs, res.options, meta={"title": "T", "author": "A", "notes": "n"},
                          cases=[case])
    ex = exporters.load_extras(p)
    assert ex["meta"]["title"] == "T" and ex["cases"][0]["name"] == "Base"
    assert ex["cases"][0]["params"] == res.inputs
    assert ex["cases"][0]["values"]["tsw"] == res.C["Tsw_max"]


def test_validate_params_defaults_clean():
    from steering_app.validation.validators import validate_params
    assert validate_params(default_params(), AnalysisOptions()) == []
    P = default_params()
    P["veh"]["m"] = -5.0
    assert validate_params(P, AnalysisOptions())
