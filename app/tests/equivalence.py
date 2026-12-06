"""Numerical-equivalence harness: Python core vs the ORIGINAL MATLAB model.

Reference JSON files in tests/reference/ were produced by running the
unmodified .m files (matlab_model/) with GNU Octave via make_reference.m.
Each case below applies exactly the same parameter changes as make_reference.m.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from steering_app.core.model import AnalysisOptions, run_analysis  # noqa: E402
from steering_app.core.params import default_params  # noqa: E402


def case_params(name: str):
    P = default_params()
    do_opt = False
    if name == "front_layout":
        P["steer"].update(layout="front", gamma_deg=12, d=0.09)
    elif name == "awd_aero_eta":
        P["veh"].update(drive="AWD", awdFront=0.3, ClA=3.0)
        P["kp"].update(camber_f_deg=-2, camber_r_deg=-1.5, caster_deg=4, kpi_deg=8, dx=0.01)
        P["steer"]["eta"] = 0.9
        P["man"]["amp_deg"] = 50
    elif name == "optimised_60pct":
        P["design"]["ackermannTarget"] = 60
        do_opt = True
    elif name == "ramp":
        P["man"].update(type="ramp", amp_deg=90, tEnd=3)
    return P, do_opt


CASES = ["default", "front_layout", "awd_aero_eta", "optimised_60pct", "ramp"]

# Tolerances.  Algebraic/kinematic quantities are deterministic -> near machine
# precision.  ODE outputs: MATLAB/Octave ode45 and SciPy RK45 are both
# Dormand-Prince 5(4) at RelTol 1e-6 / AbsTol 1e-8 but choose different step
# sequences, so agreement is limited by the integration tolerance.
TOL_EXACT = 1e-9          # relative to max |reference|
TOL_GAMMA_DEG = 2e-3      # fminbnd vs scipy bounded Brent, TolX = 1e-4
TOL_ODE = 2e-4            # relative to max |reference| of the signal
TOL_SCALAR = 2e-4         # relative, peak values from the ODE


def _arr(x):
    if isinstance(x, list):
        return np.array([[np.nan if v is None else v for v in r] if isinstance(r, list)
                         else (np.nan if r is None else r) for r in x], float)
    return np.array(np.nan if x is None else x, float)


def rel_dev(py, ref):
    py, ref = np.asarray(py, float), _arr(ref)
    py = py.reshape(ref.shape)
    both_nan = np.isnan(py) & np.isnan(ref)
    if np.any(np.isnan(py) != np.isnan(ref)):
        return np.inf
    d = np.abs(py - ref)[~both_nan]
    scale = np.nanmax(np.abs(ref)) if np.any(~np.isnan(ref)) else 1.0
    scale = scale if scale > 0 else 1.0
    return float(np.max(d) / scale) if d.size else 0.0


SERIES = {
    "theta": lambda R: R["theta"], "u": lambda R: R["u"], "delta": lambda R: R["delta"],
    "alpha": lambda R: R["alpha"], "Fz": lambda R: R["Fz"], "Fy": lambda R: R["Fy"],
    "Fx": lambda R: R["Fx"], "Mz": lambda R: R["Mz"], "ay": lambda R: R["ay"],
    "vy": lambda R: R["vy"], "r": lambda R: R["r"],
    "MLZ": lambda R: R["ML"]["Z"], "MRZ": lambda R: R["MR"]["Z"],
    "MLV": lambda R: R["ML"]["V"], "MLt": lambda R: R["ML"]["t"], "MLl": lambda R: R["ML"]["l"],
    "MLtyre": lambda R: R["ML"]["tyre"], "MRV": lambda R: R["MR"]["V"],
    "MRt": lambda R: R["MR"]["t"], "MRl": lambda R: R["MR"]["l"], "MRtyre": lambda R: R["MR"]["tyre"],
    "TL": lambda R: R["S"]["TL"], "TR": lambda R: R["S"]["TR"], "FrL": lambda R: R["S"]["FrL"],
    "FrR": lambda R: R["S"]["FrR"], "Frack": lambda R: R["S"]["Frack"], "Tsw": lambda R: R["S"]["Tsw"],
}
EXACT_SERIES = {"theta", "u"}   # depend only on time, not on the ODE


def compare_case(name: str):
    """Return list of (output, deviation, tolerance, passed)."""
    with open(os.path.join(HERE, "reference", name + ".json")) as fh:
        ref = json.load(fh)
    P, do_opt = case_params(name)
    res = run_analysis(P, AnalysisOptions(do_optimise=do_opt))
    rows = []

    def add(label, dev, tol):
        rows.append((label, dev, tol, dev <= tol))

    d = ref["derived"]
    py_d = {"b0": res.P["steer"]["b0"], "ls": res.P["steer"]["ls"],
            "rackSign": res.P["steer"]["rackSign"], "n": res.P["kpg"]["n"],
            "rs": res.P["kpg"]["rs"], "lM": res.P["kpg"]["lM"],
            "alphaM": res.P["kpg"]["alphaM"], "betaZ": res.P["kpg"]["betaZ"],
            "lf": res.P["veh"]["lf"], "lr": res.P["veh"]["lr"]}
    add("derived geometry (10 values)", max(rel_dev(py_d[k], d[k]) for k in py_d), TOL_EXACT)
    # optimiser
    add("optimised gamma [deg, abs]", abs(res.opt["gamma_deg"] - ref["opt"]["gamma_deg"]), TOL_GAMMA_DEG)
    add("optimiser RMS error [deg, abs]", abs(res.opt["rmsErr_deg"] - ref["opt"]["rmsErr_deg"]), 1e-5)
    add("initial RMS error [rel]", rel_dev(res.opt["rmsErr_initial_deg"], ref["opt"]["rmsErr_initial_deg"]), TOL_EXACT)
    # kinematics study: exact unless the optimised gamma was applied
    tolA = TOL_EXACT if not do_opt else 1e-4
    for k in ("theta_deg", "inner_deg", "outer_deg", "innerAck_deg", "pctAck", "ratio"):
        add(f"Ackermann study: {k}", rel_dev(res.A[k], ref["A"][k]), tolA)
    for k in ("theta_lock_deg", "inner_lock_deg", "outer_lock_deg", "pctAck_lock",
              "Rout_lock", "ratio_centre"):
        add(f"Ackermann study: {k}", rel_dev(res.A[k], ref["A"][k]), tolA)
    # time histories
    for tag, R, rR in (("manoeuvre", res.R, ref["R"]), ("sine", res.R2, ref["R2"])):
        add(f"{tag}: time vector", rel_dev(R["t"], rR["t"]), TOL_EXACT)
        for k, f in SERIES.items():
            tol = TOL_EXACT if (k in EXACT_SERIES and not do_opt) else TOL_ODE
            add(f"{tag}: {k}(t)", rel_dev(f(R), rR[k]), tol)
    add("paper formulation Z right(t)", rel_dev(res.R["paper"]["M"]["d"]["Z"], ref["R"]["paperZd"]), TOL_ODE)
    add("paper formulation Z left(t)", rel_dev(res.R["paper"]["M"]["l"]["Z"], ref["R"]["paperZl"]), TOL_ODE)
    if ref["R"]["devR"] is not None:
        add("exact-vs-paper deviation R [%-pt]", abs(res.R["paper"]["devR_pct"] - ref["R"]["devR"]), 0.01)
        add("exact-vs-paper deviation L [%-pt]", abs(res.R["paper"]["devL_pct"] - ref["R"]["devL"]), 0.01)
    # structural checks / peaks
    for tag, C, rC in (("checks", res.C, ref["C"]), ("sine checks", res.C2, ref["C2"])):
        for grp in ("tieRod", "rack", "column"):
            for k, v in rC[grp].items():
                exact = k in ("area", "length") or (k == "Pcr")
                add(f"{tag}: {grp}.{k}", rel_dev(C[grp][k], v),
                    TOL_EXACT if exact and not do_opt else TOL_SCALAR)
        add(f"{tag}: Tsw_max", rel_dev(C["Tsw_max"], rC["Tsw_max"]), TOL_SCALAR)
        add(f"{tag}: PASS/FAIL verdicts identical",
            0.0 if (C["pass"] == rC["pass"] and C["Tsw_ok"] == rC["Tsw_ok"]) else 1.0, 0.0)
    return rows


if __name__ == "__main__":
    allok = True
    for c in CASES:
        rows = compare_case(c)
        worst_ode = max(r[1] for r in rows if "(t)" in r[0])
        n_fail = sum(not r[3] for r in rows)
        allok &= n_fail == 0
        print(f"{c:18s} checks={len(rows):3d} failed={n_fail}  worst time-history dev={worst_ode:.2e}")
        for r in rows:
            if not r[3]:
                print("   FAIL", r)
    print("ALL EQUIVALENT" if allok else "DIFFERENCES FOUND")
