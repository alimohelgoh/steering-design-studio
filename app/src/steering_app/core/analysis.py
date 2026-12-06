"""Design analyses: port of ``ackermann_analysis.m``, ``optimize_trapezoid.m``
and ``structural_checks.m``."""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.optimize import minimize_scalar

from .kinematics import steering_kinematics
from .params import derive_params

ACK_TRUNC_WARNING = ("Linkage reaches toggle before full rack travel; "
                     "Ackermann study truncated.")


def ackermann_analysis(P: dict, nPts: int = 301, warnings_out: set | None = None) -> dict:
    S = P["steer"]
    uMax = S["rackTravelMax"]
    theta = np.linspace(0, uMax / S["rp"], nPts)
    u = S["rackSign"] * S["rp"] * theta
    K = steering_kinematics(P, u)
    ok = K["valid"]
    if not np.all(ok) and warnings_out is not None:
        warnings_out.add(ACK_TRUNC_WARNING)
    theta = theta[ok]
    dI = K["dL"][ok]
    dO = K["dR"][ok]

    A = {"theta_deg": np.degrees(theta), "inner_deg": np.degrees(dI), "outer_deg": np.degrees(dO)}
    L = P["veh"]["L"]
    b0 = S["b0"]
    with np.errstate(divide="ignore", invalid="ignore"):
        diAck = np.arctan2(1.0, 1.0 / np.tan(dO) - b0 / L)
        diAck = np.where(dO <= 0, 0.0, diAck)
        A["innerAck_deg"] = np.degrees(diAck)
        pct = 100 * (dI - dO) / (diAck - dO)
        pct[np.degrees(dO) < 1] = np.nan
        A["pctAck"] = pct
        dm = 0.5 * (dI + dO)
        A["ratio"] = np.gradient(theta) / np.gradient(dm)
        Rout = L / np.sin(dO)
        A["Rout"] = np.where(dO <= 0, np.inf, Rout)

    A["theta_lock_deg"] = A["theta_deg"][-1]
    A["inner_lock_deg"] = A["inner_deg"][-1]
    A["outer_lock_deg"] = A["outer_deg"][-1]
    A["pctAck_lock"] = A["pctAck"][-1]
    A["Rout_lock"] = A["Rout"][-1]
    A["ratio_centre"] = A["ratio"][1]
    A["Kcentre"] = steering_kinematics(P, 0.0)
    A["Klock"] = steering_kinematics(P, S["rackSign"] * S["rp"] * theta[-1])
    return A


def _ack_cost(P, g, target, outerMax_deg):
    P = copy.deepcopy(P)
    P["steer"]["gamma_deg"] = g
    P = derive_params(P)
    u = np.linspace(0, 1.5 * P["steer"]["rackTravelMax"], 400) * P["steer"]["rackSign"]
    K = steering_kinematics(P, u)
    with np.errstate(invalid="ignore"):
        ok = K["valid"] & (K["dR"] > 0)
    dO = K["dR"][ok]
    dI = K["dL"][ok]
    sel = (dO >= math.radians(1)) & (dO <= math.radians(outerMax_deg))
    if np.count_nonzero(sel) < 5:
        return 1e3
    dO, dI = dO[sel], dI[sel]
    diAck = np.arctan2(1.0, 1.0 / np.tan(dO) - P["steer"]["b0"] / P["veh"]["L"])
    diT = dO + target / 100 * (diAck - dO)
    return math.degrees(math.sqrt(np.mean((dI - diT) ** 2)))


def optimize_trapezoid(P: dict, target=None, outerMax_deg=None):
    """Bounded Brent search on gamma in [0, 35] deg (MATLAB fminbnd, TolX 1e-4)."""
    if target is None:
        target = P["design"]["ackermannTarget"]
    if outerMax_deg is None:
        outerMax_deg = P["design"]["outerMax_deg"]
    res = minimize_scalar(lambda g: _ack_cost(P, g, target, outerMax_deg),
                          bounds=(0, 35), method="bounded", options={"xatol": 1e-4})
    gOpt = float(res.x)
    Popt = copy.deepcopy(P)
    Popt["steer"]["gamma_deg"] = gOpt
    Popt = derive_params(Popt)
    info = {"gamma_deg": gOpt, "rmsErr_deg": float(res.fun), "target": target,
            "gamma_initial_deg": P["steer"]["gamma_deg"],
            "rmsErr_initial_deg": _ack_cost(P, P["steer"]["gamma_deg"], target, outerMax_deg)}
    return Popt, info


def structural_checks(P: dict, R: dict) -> dict:
    LF = P["str"]["loadFactor"]
    tr = P["str"]["tieRod"]
    col = P["str"]["column"]
    ls = P["steer"]["ls"]
    S = R["S"]
    T = np.concatenate([S["TL"], S["TR"]])
    C = {"tieRod": {}, "rack": {}, "column": {}}
    C["tieRod"]["Tmax_tension"] = float(max(np.max(T), 0.0))
    C["tieRod"]["Tmax_compression"] = float(max(np.max(-T), 0.0))
    di = tr["D"] - 2 * tr["t"]
    Atr = math.pi / 4 * (tr["D"] ** 2 - di**2)
    Itr = math.pi / 64 * (tr["D"] ** 4 - di**4)
    C["tieRod"]["area"] = Atr
    C["tieRod"]["sigma"] = LF * float(np.max(np.abs(T))) / Atr
    C["tieRod"]["SFyield"] = tr["Sy"] / C["tieRod"]["sigma"]
    C["tieRod"]["Pcr"] = math.pi**2 * tr["E"] * Itr / (tr["Kcol"] * ls) ** 2
    C["tieRod"]["SFbuckling"] = C["tieRod"]["Pcr"] / max(LF * C["tieRod"]["Tmax_compression"],
                                                        np.finfo(float).eps)
    C["tieRod"]["length"] = ls
    C["rack"]["Fmax"] = float(np.max(np.abs(S["Frack"])))
    C["rack"]["FmaxL"] = float(np.max(np.abs(S["FrL"])))
    C["rack"]["FmaxR"] = float(np.max(np.abs(S["FrR"])))
    Tsw = float(np.max(np.abs(S["Tsw"])))
    dc = col["D"] - 2 * col["t"]
    J = math.pi / 32 * (col["D"] ** 4 - dc**4)
    C["column"]["tau"] = LF * Tsw * (col["D"] / 2) / J
    C["column"]["SF"] = (col["Sy"] / math.sqrt(3)) / C["column"]["tau"]
    C["Tsw_max"] = Tsw
    C["Tsw_ok"] = Tsw <= P["design"]["TswMax"]
    SFmin = P["str"]["SFmin"]
    C["pass"] = bool(C["tieRod"]["SFyield"] >= SFmin and C["tieRod"]["SFbuckling"] >= SFmin
                     and C["column"]["SF"] >= SFmin and C["Tsw_ok"])
    return C
