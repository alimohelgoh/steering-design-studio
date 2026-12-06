"""Input validation.

``validate_inputs`` turns the raw text of the form into model parameters and
returns field-level error messages in plain language.  Cross-field checks
use the model's own functions (``derive_params``, ``steering_kinematics``,
``steer_profile``) so that a configuration is rejected exactly when the
model could not evaluate it - no additional limits are invented.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import numpy as np

from ..config.schema import (GROUPS, OPTION_FIELDS, TYRE_RULES, check_rule, parse_number,
                             set_value)
from ..core.kinematics import steering_kinematics
from ..core.kingpin import ModelInputError
from ..core.model import AnalysisOptions
from ..core.params import TYRE_COEFFS, default_params, derive_params
from ..core.vehicle import output_times, steer_profile


@dataclass
class ValidationResult:
    params: dict | None = None             # primary parameters (SI) if valid
    options: AnalysisOptions | None = None
    errors: dict = field(default_factory=dict)        # field id -> message
    tyre_errors: dict = field(default_factory=dict)   # (axle, coeff) -> message
    general: list = field(default_factory=list)       # messages without a field

    @property
    def ok(self) -> bool:
        return not (self.errors or self.tyre_errors or self.general)

    def count(self) -> int:
        return len(self.errors) + len(self.tyre_errors) + len(self.general)


def _plain(label: str) -> str:
    return label[0].lower() + label[1:] if label else "this value"


def max_closable_angle_deg(P: dict) -> float:
    """Largest steering-wheel angle (deg, magnitude) the linkage can reach in
    both directions before passing its toggle position (sweep, 0.1 deg)."""
    S = P["steer"]
    th = np.radians(np.arange(0, 3600.1, 0.1))
    best = 3600.0
    for sgn in (1, -1):
        K = steering_kinematics(P, S["rackSign"] * S["rp"] * sgn * th)
        bad = np.nonzero(~K["valid"])[0]
        if bad.size:
            best = min(best, math.degrees(th[bad[0] - 1]) if bad[0] > 0 else 0.0)
    return best


def validate_inputs(texts: dict, choices: dict, tyres: dict, opt_texts: dict,
                    do_optimise: bool) -> ValidationResult:
    """
    texts      field id -> text typed in the field
    choices    field id -> selected value (choice fields)
    tyres      {'front': {coeff: text|float}, 'rear': {...}, 'front_meta': {...}, ...}
    opt_texts  option field id -> text
    """
    res = ValidationResult()
    P = default_params()
    active_vals = dict(choices)

    # ---------------------------------------------------------- single fields
    for g in GROUPS:
        for _, fields in g.sections:
            for f in fields:
                if f.kind == "choice":
                    set_value(P, f.key, choices[f.id])
                    continue
                active = f.active_when is None or f.active_when(active_vals)
                text = texts.get(f.id, "")
                try:
                    v_disp = parse_number(text)
                except ValueError:
                    if not text.strip():
                        if active:
                            res.errors[f.id] = f"Enter a value for {_plain(f.label)}."
                    elif active:
                        res.errors[f.id] = f"Enter a number for {_plain(f.label)} (for example 12.5 or 1.25e1)."
                    continue
                if active:
                    msg = check_rule(f.rule, v_disp)
                    if msg:
                        res.errors[f.id] = msg
                        continue
                set_value(P, f.key, f.unit.to_si(text.replace(",", ".") if "." not in text else text))

    opts = {}
    for f in OPTION_FIELDS:
        text = opt_texts.get(f.id, "")
        try:
            v = parse_number(text)
        except ValueError:
            res.errors[f.id] = (f"Enter a value for the both-direction check {_plain(f.label)}."
                                if not text.strip() else
                                f"Enter a number for the both-direction check {_plain(f.label)}.")
            continue
        msg = check_rule(f.rule, v)
        if msg:
            res.errors[f.id] = msg
            continue
        opts[f.key[1]] = f.unit.to_si(text)

    # ------------------------------------------------------------- tyres
    for axle, pkey in (("front", "tyreFront"), ("rear", "tyreRear")):
        T = copy.deepcopy(P[pkey])
        T.update(tyres.get(axle + "_meta", {}))
        for c in TYRE_COEFFS:
            raw = tyres.get(axle, {}).get(c, T[c])
            try:
                v = parse_number(str(raw)) if isinstance(raw, str) else float(raw)
                if not math.isfinite(v):
                    raise ValueError
            except (ValueError, TypeError):
                res.tyre_errors[(axle, c)] = f"Enter a number for {c} ({axle} tyre)."
                continue
            msg = check_rule(TYRE_RULES.get(c), v)
            if msg:
                res.tyre_errors[(axle, c)] = f"{msg} ({axle} tyre)"
                continue
            T[c] = v
        P[pkey] = T

    if res.errors or res.tyre_errors:
        return res

    # --------------------------------------------------------- cross-field
    for m in ("tieRod", "column"):
        if P["str"][m]["t"] > P["str"][m]["D"] / 2:
            res.errors[f"str.{m}.t"] = ("Wall thickness cannot exceed half the outer diameter "
                                        "(that is already a solid bar).")
    if P["man"]["dt"] > P["man"]["tEnd"]:
        res.errors["man.dt"] = "The sample time must not be longer than the simulation end time."
    if "sine_tEnd" in opts and P["man"]["dt"] > opts["sine_tEnd"]:
        res.errors["opt.sine_tEnd"] = "The duration must be at least one output sample time."

    try:
        Pd = derive_params(P)
    except ModelInputError as e:
        res.general.append(str(e))
        return res
    K0 = steering_kinematics(Pd, 0.0)
    if not (K0["valid"][0] and np.isfinite(Pd["steer"]["rackSign"]) and Pd["steer"]["rackSign"] != 0
            and Pd["steer"]["ls"] > 0):
        res.errors["steer.h"] = ("The linkage cannot be assembled with this geometry. "
                                 "Check the rack length, axle-to-rack distance and steering arm.")
        return res

    # can the linkage reach the requested steering-wheel angles?
    reach = max_closable_angle_deg(Pd)
    th, _ = steer_profile(output_times(Pd["man"]), Pd["man"])
    need = float(np.max(np.abs(np.degrees(th)))) if th.size else 0.0
    if need > reach:
        res.errors["man.amp_deg"] = (f"The linkage passes its toggle position at about {reach:.0f}° of "
                                     f"steering-wheel angle, but this manoeuvre needs {need:.0f}°. "
                                     "Reduce the amplitude or change the linkage geometry.")
    if "sine_amp_deg" in opts and abs(opts["sine_amp_deg"]) > reach:
        res.errors["opt.sine_amp_deg"] = (f"The linkage passes its toggle position at about {reach:.0f}°. "
                                          "Reduce the both-direction check amplitude.")
    if res.errors:
        return res

    res.params = P
    res.options = AnalysisOptions(do_optimise=do_optimise, **opts)
    if do_optimise:
        # the optimised geometry must also reach the manoeuvre angles
        from ..core.analysis import optimize_trapezoid
        Popt, _ = optimize_trapezoid(Pd)
        r2 = max_closable_angle_deg(Popt)
        if need > r2 or abs(res.options.sine_amp_deg) > r2:
            res.general.append(f"With the optimised steering-arm angle the linkage passes its toggle "
                               f"position at about {r2:.0f}° of steering-wheel angle. Reduce the "
                               "manoeuvre amplitude or switch off 'Apply optimised angle'.")
            res.params = None
    return res


def validate_params(P: dict, options) -> list[str]:
    """Check a parameter set loaded from a file with the same rules as the Inputs tab.
    Returns the problems as text (empty when the inputs can be run)."""
    from ..config.schema import OPTION_FIELDS, all_fields, format_display, get_value
    from ..core.params import TYRE_COEFFS
    texts, choices = {}, {}
    for f in all_fields():
        v = get_value(P, f.key)
        if f.kind == "choice":
            choices[f.id] = v
        else:
            texts[f.id] = format_display(f.unit.from_si(float(v)))
    opt = {f.id: format_display(f.unit.from_si(float(getattr(options, f.key[1])))) for f in OPTION_FIELDS}
    tyres = {}
    for axle, key in (("front", "tyreFront"), ("rear", "tyreRear")):
        T = P[key]
        tyres[axle] = {c: repr(float(T[c])) for c in TYRE_COEFFS}
        tyres[axle + "_meta"] = {"name": T.get("name", ""), "ISO_W_SIGN": bool(T.get("ISO_W_SIGN", False))}
    vr = validate_inputs(texts, choices, tyres, opt, options.do_optimise)
    out = [f"{fid}: {m}" for fid, m in vr.errors.items()]
    out += [f"{axle} tyre {c}: {m}" for (axle, c), m in vr.tyre_errors.items()]
    out += list(vr.general)
    return out
