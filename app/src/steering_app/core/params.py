"""Model parameters: port of ``steering_params.m`` and ``derive_params.m``.

Parameters are kept as nested dictionaries whose keys are identical to the
MATLAB structure fields (``P['steer']['p']`` <-> ``P.steer.p``) so that the
mapping to the original model is one-to-one.  All values are SI (m, kg, N,
s, rad) unless the key ends in ``_deg``.
"""
from __future__ import annotations

import copy
import math

import numpy as np


def tyre_default() -> dict:
    """Representative MF 5.2 coefficients (``tyre_default`` in steering_params.m)."""
    T = {
        "name": "Default Formula Student slick",
        "FNOMIN": 1000.0,
        "UNLOADED_RADIUS": 0.235,
        # scaling factors
        "LFZO": 1.0, "LCY": 1.0, "LMUY": 1.0, "LEY": 1.0, "LKY": 1.0, "LHY": 1.0,
        "LVY": 1.0, "LGAY": 1.0, "LTR": 1.0, "LRES": 1.0, "LGAZ": 1.0,
        # lateral force, pure side slip
        "PCY1": 1.45,
        "PDY1": 1.65, "PDY2": -0.12, "PDY3": 0.50,
        "PEY1": -0.20, "PEY2": -0.30, "PEY3": 0.00, "PEY4": 0.00,
        "PKY1": 40.0, "PKY2": 1.80, "PKY3": 0.30,
        "PHY1": 0.0, "PHY2": 0.0, "PHY3": 0.0,
        "PVY1": 0.0, "PVY2": 0.0, "PVY3": 0.10, "PVY4": 0.0,
        # aligning torque, pure side slip (fitted to measured data)
        "QBZ1": 6.4015, "QBZ2": 1.1186, "QBZ3": 0.0, "QBZ4": 0.0, "QBZ5": 0.0,
        "QBZ9": 0.0, "QBZ10": 0.0,
        "QCZ1": 1.3540,
        "QDZ1": 0.1515, "QDZ2": -0.0404, "QDZ3": 0.0, "QDZ4": 0.0,
        "QDZ6": 0.0, "QDZ7": 0.0, "QDZ8": 0.0, "QDZ9": 0.0,
        "QEZ1": -4.6235, "QEZ2": -1.3546, "QEZ3": 0.0, "QEZ4": 0.0, "QEZ5": 0.0,
        "QHZ1": 0.0, "QHZ2": 0.0, "QHZ3": 0.0, "QHZ4": 0.0,
        "ISO_W_SIGN": False,
    }
    return T


#: Names of the numeric Magic Formula coefficients (in display order).
TYRE_COEFFS = [k for k in tyre_default() if k not in ("name", "ISO_W_SIGN")]


def default_params() -> dict:
    """Primary (user-editable) parameters with the original default values."""
    P = {
        "veh": {
            "m": 290.0, "Iz": 120.0, "L": 1.550, "wf": 0.47, "h": 0.300,
            "tf": 1.220, "tr": 1.180, "hrcf": 0.030, "hrcr": 0.050, "chi_f": 0.52,
            "ClA": 0.0, "aeroBal": 0.45, "CdA": 1.1, "rho": 1.20, "f_rr": 0.015,
            "tau_lt": 0.08, "g": 9.81, "drive": "RWD", "awdFront": 0.0,
        },
        "steer": {
            "layout": "rear", "p": 0.075, "gamma_deg": 14.0, "d": 0.085,
            "h": 0.420, "Dp": 0.020, "eta": 1.00, "rackTravelMax": 0.030,
        },
        "kp": {
            "r": 0.235, "kpi_deg": 6.0, "caster_deg": 6.0, "dx": 0.000,
            "dy": 0.055, "camber_f_deg": -1.0, "camber_r_deg": -1.0,
        },
        "tyreFront": tyre_default(),
        "tyreRear": tyre_default(),
        "man": {
            "V": 50 / 3.6, "type": "paper", "amp_deg": -70.0, "tRise": 1.30,
            "tHold": 0.30, "tFall": 1.20, "freq": 0.5, "tEnd": 3.0, "dt": 0.005,
        },
        "str": {
            "tieRod": {"D": 0.015875, "t": 0.00124, "E": 205e9, "Sy": 460e6, "Kcol": 1.0},
            "column": {"D": 0.019050, "t": 0.00165, "Sy": 460e6},
            "loadFactor": 2.0,
            "SFmin": 1.5,
        },
        "design": {
            "TswMax": 20.0, "ackermannTarget": 100.0, "outerMax_deg": 25.0,
            "turnRadiusMax": 4.5,
        },
    }
    return P


def steering_params() -> dict:
    """Port of ``steering_params.m``: defaults + derived quantities."""
    return derive_params(default_params())


def derive_params(P: dict) -> dict:
    """Port of ``derive_params.m``.  Returns a new (deep-copied) dict."""
    from .kingpin import kingpin_geometry
    from .kinematics import steering_kinematics

    P = copy.deepcopy(P)
    v = P["veh"]
    v["lf"] = (1 - v["wf"]) * v["L"]
    v["lr"] = v["wf"] * v["L"]

    P["kpg"] = kingpin_geometry(P["kp"])

    S = P["steer"]
    S["b0"] = v["tf"] - 2 * P["kpg"]["rs"]
    S["gamma"] = math.radians(S["gamma_deg"])
    S["rp"] = S["Dp"] / 2

    layout = S["layout"].lower()
    if layout == "rear":
        S["ls"] = math.hypot(S["b0"] / 2 - S["h"] / 2 - S["p"] * math.sin(S["gamma"]),
                             S["d"] - S["p"] * math.cos(S["gamma"]))
    elif layout == "front":
        S["ls"] = math.hypot(S["b0"] / 2 - S["h"] / 2 + S["p"] * math.sin(S["gamma"]),
                             S["d"] - S["p"] * math.cos(S["gamma"]))
    else:
        raise ValueError("P.steer.layout must be 'rear' or 'front'.")

    S["rackSign"] = 1.0
    K = steering_kinematics(P, 1e-4)
    S["rackSign"] = float(np.sign(K["dL"][0]))
    return P


def primary_params(P: dict) -> dict:
    """Strip derived fields (lf, lr, kpg, b0, gamma, rp, ls, rackSign)."""
    Q = copy.deepcopy(P)
    Q.pop("kpg", None)
    for k in ("lf", "lr"):
        Q["veh"].pop(k, None)
    for k in ("b0", "gamma", "rp", "ls", "rackSign"):
        Q["steer"].pop(k, None)
    return Q
