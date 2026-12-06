"""Input schema: the single mapping between GUI fields and model parameters.

Each field maps a model key path (identical to the MATLAB structure field)
to a user-facing label, engineering symbol, display unit, tooltip and the
validation rules. Only limits that the model itself establishes are encoded
(divisions, definitions of shares/efficiencies, the positive kingpin
inclination and caster restriction, tube wall geometry); no physical "reasonable range"
limits are invented.

Display units are converted to the model's SI units with exact decimal
arithmetic so that, e.g., entering 1.24 mm gives exactly the double 0.00124
used by the original model.
"""
from __future__ import annotations

import re

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Callable

# ---------------------------------------------------------------- unit system


@dataclass(frozen=True)
class Unit:
    label: str
    factor: Decimal | None = None      # display * factor = SI (exact decimal)
    special: str | None = None         # 'kmh'

    def to_si(self, text: str) -> float:
        d = Decimal(text.strip())
        if self.special == "kmh":
            return float(d) / 3.6            # same operation as MATLAB 50/3.6
        if self.factor is None:
            return float(d)
        return float(d * self.factor)

    def from_si(self, v: float) -> float:
        if self.special == "kmh":
            return v * 3.6
        if self.factor is None:
            return v
        return float(Decimal(repr(v)) / self.factor)


U_NONE = Unit("")
U_MM = Unit("mm", Decimal("0.001"))
U_M = Unit("m")
U_KG = Unit("kg")
U_KGM2 = Unit("kg·m²")
U_PCT = Unit("%", Decimal("0.01"))      # model stores a fraction
U_PCT_VAL = Unit("%")                   # model stores the percentage itself
U_DEG = Unit("\u00b0")
U_S = Unit("s")
U_HZ = Unit("Hz")
U_KMH = Unit("km/h", special="kmh")
U_GPA = Unit("GPa", Decimal("1e9"))
U_MPA = Unit("MPa", Decimal("1e6"))
U_N = Unit("N")
U_NM = Unit("N·m")
U_M2 = Unit("m²")
U_KGM3 = Unit("kg/m³")
U_MS2 = Unit("m/s²")


# -------------------------------------------------------------------- fields
_ROMAN = {"SF"}            # abbreviations, set upright


def italic_symbol(sym: str) -> str:
    """Quantity symbols in italic, descriptive subscripts upright (ISO 80000 style)."""
    if not sym or "<i>" in sym:
        return sym
    out = []
    for part in re.split(r"(<sub>.*?</sub>)", sym):
        if not part or part.startswith("<sub>") or part in _ROMAN:
            out.append(part)
        else:
            out.append(re.sub(r"([A-Za-z\u0370-\u03ff]+)", r"<i>\1</i>", part))
    return "".join(out)


@dataclass
class Rule:
    gt: float | None = None
    ge: float | None = None
    lt: float | None = None
    le: float | None = None
    ne: float | None = None
    msg: str = ""


@dataclass
class Field:
    key: tuple                      # path into the parameter dict
    label: str
    symbol: str = ""
    unit: Unit = U_NONE
    tip: str = ""
    rule: Rule | None = None
    kind: str = "float"             # 'float' | 'choice'
    choices: tuple = ()             # (value, label) pairs for 'choice'
    active_when: Callable[[dict], bool] | None = None   # relevance condition
    inactive_note: str = ""

    def __post_init__(self):
        self.symbol = italic_symbol(self.symbol)

    @property
    def id(self) -> str:
        return ".".join(self.key)


@dataclass
class Group:
    id: str
    title: str
    subtitle: str
    sections: list = field(default_factory=list)     # list of (section title, [Field])


def _pos(what):
    return Rule(gt=0, msg=f"Enter a {what} greater than zero.")


def _share(what):
    return Rule(ge=0, le=100, msg=f"Enter {what} between 0 and 100 %.")


def get_value(P: dict, key: tuple):
    d = P
    for k in key:
        d = d[k]
    return d


def set_value(P: dict, key: tuple, value):
    d = P
    for k in key[:-1]:
        d = d[k]
    d[key[-1]] = value


def _is_awd(vals):
    return vals.get("veh.drive") == "AWD"


def _man(t):
    return lambda vals: vals.get("man.type") == t


GROUPS: list[Group] = [
    Group("vehicle", "Vehicle", "Mass properties, dimensions and load transfer", [
        ("Mass and inertia", [
            Field(("veh", "m"), "Total mass incl. driver", "m", U_KG, "Vehicle mass with driver.", _pos("mass")),
            Field(("veh", "Iz"), "Yaw moment of inertia", "I<sub>z</sub>", U_KGM2, "About the vertical axis through the CG.", _pos("yaw inertia")),
            Field(("veh", "wf"), "Static front weight share", "w<sub>f</sub>", U_PCT, "Share of static weight on the front axle.", _share("the front weight share")),
            Field(("veh", "h"), "CG height", "h", U_MM, "Height of the centre of gravity above ground."),
        ]),
        ("Dimensions", [
            Field(("veh", "L"), "Wheelbase", "L", U_MM, "", _pos("wheelbase")),
            Field(("veh", "tf"), "Front track", "t<sub>f</sub>", U_MM, "Distance between front tyre contact centres.", _pos("front track")),
            Field(("veh", "tr"), "Rear track", "t<sub>r</sub>", U_MM, "Distance between rear tyre contact centres.", _pos("rear track")),
        ]),
        ("Roll and load transfer", [
            Field(("veh", "hrcf"), "Front roll-centre height", "h<sub>rc,f</sub>", U_MM),
            Field(("veh", "hrcr"), "Rear roll-centre height", "h<sub>rc,r</sub>", U_MM),
            Field(("veh", "chi_f"), "Front roll-stiffness share", "χ<sub>f</sub>", U_PCT, "Front share of total roll stiffness.", _share("the front roll-stiffness share")),
            Field(("veh", "tau_lt"), "Load-transfer time constant", "τ", U_S, "First-order lag of lateral load transfer (roll dynamics).", _pos("time constant")),
        ]),
        ("Aerodynamics and resistance", [
            Field(("veh", "ClA"), "Downforce coefficient × area", "C<sub>L</sub>A", U_M2, "Zero means no aerodynamic downforce."),
            Field(("veh", "aeroBal"), "Front downforce share", "", U_PCT, "", _share("the front downforce share")),
            Field(("veh", "CdA"), "Drag coefficient × area", "C<sub>D</sub>A", U_M2),
            Field(("veh", "rho"), "Air density", "ρ", U_KGM3),
            Field(("veh", "f_rr"), "Rolling-resistance coefficient", "f<sub>rr</sub>", U_NONE),
            Field(("veh", "g"), "Gravitational acceleration", "g", U_MS2, "", _pos("gravitational acceleration")),
        ]),
        ("Drivetrain", [
            Field(("veh", "drive"), "Driven axles", "", kind="choice",
                  choices=(("RWD", "Rear-wheel drive"), ("AWD", "All-wheel drive"))),
            Field(("veh", "awdFront"), "Front share of tractive force", "", U_PCT,
                  "Used only with all-wheel drive.", _share("the front tractive-force share"),
                  active_when=_is_awd, inactive_note="AWD only"),
        ]),
    ]),
    Group("steering", "Steering linkage", "Rack-and-pinion steering trapezoid", [
        ("Layout", [
            Field(("steer", "layout"), "Rack position", "", kind="choice",
                  choices=(("rear", "Behind the front axle"),
                           ("front", "Ahead of the front axle"))),
        ]),
        ("Trapezoid geometry", [
            Field(("steer", "p"), "Steering-arm length", "p", U_MM, "Length of the steering arm on the wheel hub.", _pos("steering-arm length")),
            Field(("steer", "gamma_deg"), "Steering-arm angle", "γ", U_DEG,
                  "Angle between steering arm and vehicle x-axis. Rear rack: measured inboard. Front rack: measured outboard."),
            Field(("steer", "d"), "Axle-to-rack distance", "d", U_MM, "Plan-view distance between front axle and rack."),
            Field(("steer", "h"), "Rack length (inner joints)", "l<sub>rack</sub>", U_MM, "Distance between the rack's inner ball joints."),
        ]),
        ("Rack and pinion", [
            Field(("steer", "Dp"), "Pinion pitch diameter", "D<sub>p</sub>", U_MM, "", _pos("pinion diameter")),
            Field(("steer", "eta"), "Rack-and-pinion efficiency", "η", U_PCT, "100 % means no friction losses.",
                  Rule(gt=0, le=100, msg="Enter an efficiency greater than 0 and at most 100 %.")),
            Field(("steer", "rackTravelMax"), "Rack travel to steering stop", "", U_MM, "Each side, from centre.", _pos("rack travel")),
        ]),
    ]),
    Group("kingpin", "Kingpin & wheel", "Kingpin axis position and wheel alignment", [
        ("Kingpin axis", [
            Field(("kp", "kpi_deg"), "Kingpin inclination", "λ", U_DEG, "Must be positive.",
                  Rule(gt=0, msg="Enter a kingpin inclination greater than 0\u00b0.")),
            Field(("kp", "caster_deg"), "Caster angle", "υ", U_DEG, "Must be positive.",
                  Rule(gt=0, msg="Enter a caster angle greater than 0\u00b0.")),
            Field(("kp", "dx"), "Wheel centre to kingpin, along x", "d<sub>x</sub>", U_MM, "At hub height."),
            Field(("kp", "dy"), "Wheel centre to kingpin, along y", "d<sub>y</sub>", U_MM, "At hub height."),
        ]),
        ("Wheel", [
            Field(("kp", "r"), "Static wheel radius", "r", U_MM, "", _pos("wheel radius")),
            Field(("kp", "camber_f_deg"), "Static camber, front", "", U_DEG, "Negative values tilt the top of the wheel inboard."),
            Field(("kp", "camber_r_deg"), "Static camber, rear", "", U_DEG, "Negative values tilt the top of the wheel inboard."),
        ]),
    ]),
    Group("manoeuvre", "Manoeuvre", "Steering input for the time simulation", [
        ("Steering input", [
            Field(("man", "type"), "Manoeuvre", "", kind="choice",
                  choices=(("paper", "Ramp, hold, return"),
                           ("sine", "Sine steer"), ("ramp", "Slow linear ramp"))),
            Field(("man", "V"), "Forward speed (constant)", "V", U_KMH, "", _pos("speed")),
            Field(("man", "amp_deg"), "Steering-wheel amplitude", "θ", U_DEG, "Negative values turn right."),
        ]),
        ("Timing", [
            Field(("man", "tRise"), "Ramp-up time", "", U_S, "", _pos("ramp-up time"), active_when=_man("paper"), inactive_note="Ramp, hold, return only"),
            Field(("man", "tHold"), "Hold time", "", U_S, "", Rule(ge=0, msg="Enter a hold time of 0 s or more."), active_when=_man("paper"), inactive_note="Ramp, hold, return only"),
            Field(("man", "tFall"), "Return time", "", U_S, "", _pos("return time"), active_when=_man("paper"), inactive_note="Ramp, hold, return only"),
            Field(("man", "freq"), "Sine frequency", "f", U_HZ, "", _pos("frequency"), active_when=_man("sine"), inactive_note="Sine steer only"),
            Field(("man", "tEnd"), "Simulation end time", "", U_S, "", _pos("end time")),
            Field(("man", "dt"), "Output sample time", "Δt", U_S, "Spacing of the reported time samples.", _pos("sample time")),
        ]),
    ]),
    Group("structure", "Structure & targets", "Members to check and design acceptance limits", [
        ("Tie rod (round tube, pinned-pinned)", [
            Field(("str", "tieRod", "D"), "Outer diameter", "D", U_MM, "", _pos("diameter")),
            Field(("str", "tieRod", "t"), "Wall thickness", "t", U_MM, "At most half the outer diameter (solid bar).", _pos("wall thickness")),
            Field(("str", "tieRod", "E"), "Young's modulus", "E", U_GPA, "", _pos("Young's modulus")),
            Field(("str", "tieRod", "Sy"), "Yield strength", "S<sub>y</sub>", U_MPA, "", _pos("yield strength")),
            Field(("str", "tieRod", "Kcol"), "Effective-length factor", "K", U_NONE, "1.0 for a pinned-pinned column.", _pos("effective-length factor")),
        ]),
        ("Steering column (round tube in torsion)", [
            Field(("str", "column", "D"), "Outer diameter", "D", U_MM, "", _pos("diameter")),
            Field(("str", "column", "t"), "Wall thickness", "t", U_MM, "At most half the outer diameter (solid bar).", _pos("wall thickness")),
            Field(("str", "column", "Sy"), "Yield strength", "S<sub>y</sub>", U_MPA, "", _pos("yield strength")),
        ]),
        ("Safety", [
            Field(("str", "loadFactor"), "Design load factor", "", U_NONE, "Applied to manoeuvre peak loads (kerb strike, misuse).", _pos("load factor")),
            Field(("str", "SFmin"), "Minimum safety factor", "SF<sub>min</sub>", U_NONE, "", _pos("safety factor")),
        ]),
        ("Design targets", [
            Field(("design", "TswMax"), "Max steering-wheel torque", "", U_NM, "", _pos("torque limit")),
            Field(("design", "turnRadiusMax"), "Max outer turning radius", "", U_M, "", _pos("radius")),
            Field(("design", "ackermannTarget"), "Target Ackermann (optimiser)", "", U_PCT_VAL, "Used by the steering-arm angle optimiser."),
            Field(("design", "outerMax_deg"), "Outer-wheel range for fit", "", U_DEG,
                  "The optimiser fits outer-wheel angles from 1\u00b0 up to this value.",
                  Rule(gt=1, msg="Enter an angle above 1\u00b0.")),
        ]),
    ]),
]

# Analysis options that main_steering_design.m sets in the script body
OPTION_FIELDS = [
    Field(("opt", "sine_amp_deg"), "Amplitude", "θ", U_DEG, "Default 60\u00b0."),
    Field(("opt", "sine_freq"), "Frequency", "f", U_HZ, "Default 0.5 Hz.", _pos("frequency")),
    Field(("opt", "sine_tEnd"), "Duration", "", U_S, "Default 4 s.", _pos("duration")),
]

# Tyre coefficient rules (divisions in the Magic Formula)
TYRE_RULES = {
    "FNOMIN": Rule(gt=0, msg="Nominal load must be greater than zero."),
    "UNLOADED_RADIUS": Rule(gt=0, msg="Unloaded radius must be greater than zero."),
    "LFZO": Rule(gt=0, msg="LFZO must be greater than zero."),
    "LMUY": Rule(ne=0, msg="LMUY must not be zero."),
    "PKY2": Rule(ne=0, msg="PKY2 must not be zero."),
    "PCY1": Rule(ne=0, msg="PCY1 must not be zero."),
}


def all_fields():
    for g in GROUPS:
        for _, fields in g.sections:
            yield from fields


def field_by_id(fid: str) -> Field:
    for f in all_fields():
        if f.id == fid:
            return f
    for f in OPTION_FIELDS:
        if f.id == fid:
            return f
    raise KeyError(fid)


def check_rule(rule: Rule | None, v: float) -> str | None:
    if rule is None:
        return None
    bad = ((rule.gt is not None and not v > rule.gt) or
           (rule.ge is not None and not v >= rule.ge) or
           (rule.lt is not None and not v < rule.lt) or
           (rule.le is not None and not v <= rule.le) or
           (rule.ne is not None and v == rule.ne))
    return rule.msg if bad else None


def parse_number(text: str) -> float:
    """Parse a user-entered number (decimal or scientific notation)."""
    t = text.strip().replace(",", ".") if text.count(",") == 1 and "." not in text else text.strip()
    if not t:
        raise ValueError("empty")
    try:
        Decimal(t)
    except InvalidOperation as e:
        raise ValueError("not a number") from e
    v = float(t)
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError("not finite")
    return v


def format_display(v: float) -> str:
    """Format a value for an input field without losing precision."""
    s = f"{v:.12g}"
    return s
