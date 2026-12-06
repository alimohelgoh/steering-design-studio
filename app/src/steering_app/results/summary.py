"""Results processing: one definition of every reported quantity.

The Results page, CSV/Excel summaries and the PDF report all use these rows,
so a value can never be shown with different meaning or precision in two
places. Values are kept at full precision; ``fmt`` affects display only.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np

from ..config.schema import GROUPS, OPTION_FIELDS, get_value


MINUS = "\u2212"
THIN = "\u202f"


def num(v: float, spec: str = ".2f") -> str:
    """Book number style: true minus sign, thin space between thousands from 10 000 up."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    if isinstance(v, float) and math.isinf(v):
        return "\u221e" if v > 0 else MINUS + "\u221e"
    if abs(v) >= 10000:
        spec = "," + spec
    t = format(v, spec).replace(",", THIN)
    if t.startswith("-"):
        t = MINUS + t[1:] if float(t.replace(THIN, "").replace(MINUS, "-")) != 0 else t[1:]
    return t


def html_to_plain(html: str) -> str:
    """'<i>l</i><sub>s</sub>' becomes 'ls' (for CSV and plain-text exports)."""
    return re.sub(r"<[^>]+>", "", html)


@dataclass
class Row:
    name: str                          # plain description, no symbol
    value: float | str
    unit: str = ""
    fmt: str = ".2f"
    status: str | None = None          # 'pass' | 'fail' | None
    note: str = ""
    sym: str = ""                      # HTML symbol, e.g. '<i>l</i><sub>s</sub>'

    def display(self) -> str:
        if isinstance(self.value, str):
            return self.value
        return num(self.value, self.fmt)

    def with_unit(self) -> str:
        """Value and unit; the degree sign and ':1' follow the number without a space."""
        d = self.display()
        if not self.unit or d == "n/a":
            return d
        return d + self.unit if self.unit in (DEG, ":1", "%") and self.unit != "%" else f"{d} {self.unit}"

    def html_name(self) -> str:
        return f"{self.name}, {self.sym}" if self.sym else self.name

    def plain_name(self) -> str:
        return f"{self.name}, {html_to_plain(self.sym)}" if self.sym else self.name


DEG = "\u00b0"


def _pf(ok):
    return "pass" if ok else "fail"


DEG = "\u00b0"


def headline(res) -> dict:
    """Primary and secondary key results for the summary strip."""
    P, A, C = res.P, res.A, res.C
    return {
        "primary": Row("Peak steering-wheel torque", C["Tsw_max"], "N\u00b7m", ".2f", _pf(C["Tsw_ok"]),
                       f"limit {num(P['design']['TswMax'], 'g')} N\u00b7m"),
        "secondary": [
            Row("Peak total rack force", C["rack"]["Fmax"], "N", ".0f"),
            Row("Ackermann at full lock", A["pctAck_lock"], "%", ".1f", None,
                f"target {num(P['design']['ackermannTarget'], 'g')} %"),
            Row("Outer turning radius", A["Rout_lock"], "m", ".2f",
                _pf(A["Rout_lock"] <= P["design"]["turnRadiusMax"]),
                f"limit {num(P['design']['turnRadiusMax'], 'g')} m"),
            Row("Steering ratio on centre", A["ratio_centre"], ":1", ".2f"),
            Row("Peak lateral acceleration", float(np.max(np.abs(res.R["ay"]))) / P["veh"]["g"], "g", ".2f"),
        ],
    }


def sections(res) -> list[tuple[str, list[Row]]]:
    P, A, opt, R, C, C2 = res.P, res.A, res.opt, res.R, res.C, res.C2
    S, kpg, s = P["steer"], P["kpg"], P["str"]
    SFmin = s["SFmin"]
    i = lambda t, sub="": f"<i>{t}</i>" + (f"<sub>{sub}</sub>" if sub else "")   # noqa: E731
    out = []
    out.append(("Derived geometry", [
        Row("Tie-rod length", 1e3 * S["ls"], "mm", ".1f", sym=i("l", "s")),
        Row("Kingpin ground-point spacing", 1e3 * S["b0"], "mm", ".1f", sym=i("b", "0")),
        Row("Scrub radius", 1e3 * kpg["rs"], "mm", ".1f", sym=i("r", "s")),
        Row("Mechanical trail", 1e3 * kpg["n"], "mm", ".1f", sym=i("n")),
        Row("Kingpin moment arm", 1e3 * kpg["lM"], "mm", ".1f", sym=i("l", "M")),
        Row("Moment-arm angle", math.degrees(kpg["alphaM"]), DEG, ".2f", sym=i("\u03b1", "M")),
        Row("Kingpin angle to vertical", math.degrees(kpg["betaZ"]), DEG, ".2f", sym=i("\u03b2", "Z")),
        Row("Rack travel per pinion revolution", 1e3 * math.pi * S["Dp"], "mm", ".1f", sym="\u03c0" + i("D", "p")),
        Row("Steering-arm angle used", S["gamma_deg"], DEG, ".2f", None,
            "optimised value applied" if res.options.do_optimise else "", sym=i("\u03b3")),
    ]))
    out.append(("Kinematics at full lock", [
        Row("Steering-wheel angle", A["theta_lock_deg"], DEG, ".1f", sym=i("\u03b8", "lock")),
        Row("Inner wheel angle", A["inner_lock_deg"], DEG, ".2f", sym=i("\u03b4", "i")),
        Row("Outer wheel angle", A["outer_lock_deg"], DEG, ".2f", sym=i("\u03b4", "o")),
        Row("Ackermann", A["pctAck_lock"], "%", ".1f"),
        Row("Steering ratio on centre", A["ratio_centre"], ":1", ".2f", sym=i("i", "s")),
        Row("Outer-wheel turning radius", A["Rout_lock"], "m", ".2f",
            _pf(A["Rout_lock"] <= P["design"]["turnRadiusMax"]),
            f"limit {num(P['design']['turnRadiusMax'], 'g')} m", sym=i("R", "o")),
        Row(f"Optimised steering-arm angle for {num(opt['target'], 'g')} % Ackermann", opt["gamma_deg"], DEG,
            ".2f", None, "applied" if res.options.do_optimise else "not applied", sym=i("\u03b3", "opt")),
        Row("RMS Ackermann error, optimised angle", opt["rmsErr_deg"], DEG, ".3f"),
        Row("RMS Ackermann error, input angle", opt["rmsErr_initial_deg"], DEG, ".3f"),
    ]))
    out.append(("Manoeuvre peaks", [
        Row("Lateral acceleration", float(np.max(np.abs(R["ay"]))) / P["veh"]["g"], "g", ".2f", sym=i("a", "y")),
        Row("Slip angle, left", float(np.max(np.abs(np.degrees(R["alpha"][:, 0])))), DEG, ".2f", sym=i("\u03b1", "L")),
        Row("Slip angle, right", float(np.max(np.abs(np.degrees(R["alpha"][:, 1])))), DEG, ".2f", sym=i("\u03b1", "R")),
        Row("Wheel load, front left", float(np.max(R["Fz"][:, 0])), "N", ".0f", sym=i("F", "z,FL")),
        Row("Wheel load, front right", float(np.max(R["Fz"][:, 1])), "N", ".0f", sym=i("F", "z,FR")),
        Row("Rack force from left wheel", C["rack"]["FmaxL"], "N", ".0f", sym=i("F", "r,L")),
        Row("Rack force from right wheel", C["rack"]["FmaxR"], "N", ".0f", sym=i("F", "r,R")),
        Row("Total rack force", C["rack"]["Fmax"], "N", ".0f", sym=i("F", "r")),
        Row("Tie-rod tension", C["tieRod"]["Tmax_tension"], "N", ".0f"),
        Row("Tie-rod compression", C["tieRod"]["Tmax_compression"], "N", ".0f"),
        Row("Steering-wheel torque", C["Tsw_max"], "N\u00b7m", ".2f", _pf(C["Tsw_ok"]),
            f"limit {num(P['design']['TswMax'], 'g')} N\u00b7m", sym=i("T", "sw")),
    ]))
    out.append((f"Structural checks (load factor {num(s['loadFactor'], 'g')}, "
                f"required safety factor \u2265 {num(SFmin, 'g')})", [
        Row("Tie-rod axial stress", C["tieRod"]["sigma"] / 1e6, "MPa", ".1f", sym=i("\u03c3")),
        Row("Tie-rod safety factor, yield", C["tieRod"]["SFyield"], "", ".2f", _pf(C["tieRod"]["SFyield"] >= SFmin)),
        Row("Tie-rod Euler buckling load", C["tieRod"]["Pcr"], "N", ".0f", sym=i("P", "cr")),
        Row("Tie-rod safety factor, buckling", C["tieRod"]["SFbuckling"], "", ".2f", _pf(C["tieRod"]["SFbuckling"] >= SFmin)),
        Row("Column shear stress", C["column"]["tau"] / 1e6, "MPa", ".1f", sym=i("\u03c4")),
        Row("Column safety factor, shear", C["column"]["SF"], "", ".2f", _pf(C["column"]["SF"] >= SFmin)),
    ]))
    out.append((f"Both-direction check (sine \u00b1{num(res.options.sine_amp_deg, 'g')}{DEG}, "
                f"{num(res.options.sine_freq, 'g')} Hz)", [
        Row("Steering-wheel torque", C2["Tsw_max"], "N\u00b7m", ".2f", _pf(C2["Tsw_ok"]), sym=i("T", "sw")),
        Row("Total rack force", C2["rack"]["Fmax"], "N", ".0f", sym=i("F", "r")),
        Row("Tie-rod safety factor, yield", C2["tieRod"]["SFyield"], "", ".2f", _pf(C2["tieRod"]["SFyield"] >= SFmin)),
        Row("Tie-rod safety factor, buckling", C2["tieRod"]["SFbuckling"], "", ".2f", _pf(C2["tieRod"]["SFbuckling"] >= SFmin)),
        Row("Column safety factor, shear", C2["column"]["SF"], "", ".2f", _pf(C2["column"]["SF"] >= SFmin)),
    ]))
    out.append(("Planar projection method compared with the 3-D kingpin model (right turn)", [
        Row("Mean deviation of kingpin moment, right wheel", R["paper"]["devR_pct"], "%", ".1f"),
        Row("Mean deviation of kingpin moment, left wheel", R["paper"]["devL_pct"], "%", ".1f"),
    ]))
    return out


def failed(res) -> list[Row]:
    return [r for _, rs in sections(res) for r in rs if r.status == "fail"]


def statement(res) -> str:
    """One declarative sentence that states the outcome (book style: the message first)."""
    P, C, A = res.P, res.C, res.A
    t = f"{num(C['Tsw_max'], '.1f')} N\u00b7m"
    lim = f"{num(P['design']['TswMax'], 'g')} N\u00b7m"
    if res.overall_pass:
        return (f"The design meets every check. Peak steering-wheel torque is {t}, "
                f"below the {lim} limit, and the outer wheel turns on a radius of "
                f"{num(A['Rout_lock'], '.2f')} m at full lock.")
    names = [r.name.lower() for r in failed(res)]
    uniq = list(dict.fromkeys(names))
    lst = uniq[0] if len(uniq) == 1 else ", ".join(uniq[:-1]) + " and " + uniq[-1]
    return f"The design does not meet {len(failed(res))} check{'s' if len(failed(res)) > 1 else ''}: {lst}."


ASSUMPTIONS = [
    "Linkage elements are rigid and massless. The steering trapezoid is analysed in its plan-view "
    "projection, with no bump steer or compliance.",
    "Tyres follow Magic Formula 5.2 in pure side slip. The rear axle supplies the tractive force that holds "
    "speed, without combined-slip reduction.",
    "Wheel loads are quasi-static with a first-order load-transfer lag. Forward speed is constant.",
    "Kingpin inclination and caster must be positive.",
    "Kingpin moments come from the 3-D kingpin model. The planar projection method is shown as a "
    "cross-check and is valid for right turns only.",
    "Default inputs are representative Formula Student values. The default tyre's aligning-torque "
    "coefficients are fitted to measured data; its lateral-force coefficients are representative.",
]


def input_rows(P: dict, options) -> list[tuple[str, str, str, str]]:
    """(group, parameter, value, unit) for every input, in display units."""
    rows = []
    for g in GROUPS:
        for sec, fields in g.sections:
            for f in fields:
                v = get_value(P, f.key)
                if f.kind == "choice":
                    txt = dict(f.choices).get(v, str(v))
                    rows.append((g.title, f.label, txt, ""))
                else:
                    rows.append((g.title, f.label, num(f.unit.from_si(v), ".10g"), f.unit.label))
    for f in OPTION_FIELDS:
        v = getattr(options, f.key[1])
        rows.append(("Both-direction check", f.label, num(v, ".10g"), f.unit.label))
    rows.append(("Options", "Apply optimised steering-arm angle", "yes" if options.do_optimise else "no", ""))
    for axle, key in (("Front tyre", "tyreFront"), ("Rear tyre", "tyreRear")):
        rows.append((axle, "Source", str(P[key].get("name", "")), ""))
    return rows


# Scalar results offered in the parameter study and the case comparison.
# (id, name, unit, getter, display format)
KEY_OUTPUTS = [
    ("tsw", "Peak steering-wheel torque", "N·m", lambda r: r.C["Tsw_max"], ".2f"),
    ("rack", "Peak total rack force", "N", lambda r: r.C["rack"]["Fmax"], ".0f"),
    ("ack", "Ackermann at full lock", "%", lambda r: r.A["pctAck_lock"], ".1f"),
    ("rout", "Outer turning radius", "m", lambda r: r.A["Rout_lock"], ".2f"),
    ("ratio", "Steering ratio on centre", "", lambda r: r.A["ratio_centre"], ".2f"),
    ("lock", "Steering-wheel angle to lock", DEG, lambda r: r.A["theta_lock_deg"], ".1f"),
    ("ay", "Peak lateral acceleration", "g", lambda r: float(np.max(np.abs(r.R["ay"]))) / r.P["veh"]["g"], ".2f"),
    ("sfy", "Tie-rod safety factor, yield", "", lambda r: r.C["tieRod"]["SFyield"], ".2f"),
    ("sfb", "Tie-rod safety factor, buckling", "", lambda r: r.C["tieRod"]["SFbuckling"], ".2f"),
    ("sfc", "Column safety factor, shear", "", lambda r: r.C["column"]["SF"], ".2f"),
    ("tsw2", "Both-direction peak torque", "N·m", lambda r: r.C2["Tsw_max"], ".2f"),
]


def key_values(res) -> dict:
    out = {k: float(f(res)) for k, _, _, f, _ in KEY_OUTPUTS}
    out["pass"] = bool(res.overall_pass)
    return out
