"""Wheel loads and steering-system loads: port of ``wheel_loads.m`` and
``steering_loads.m`` (paper eqs 74-89)."""
from __future__ import annotations

import numpy as np


def wheel_loads(P: dict, ax, ay, V):
    """Quasi-static vertical loads, columns [FL FR RL RR]."""
    v = P["veh"]
    m, g, L, lf, lr, h = v["m"], v["g"], v["L"], v["lf"], v["lr"], v["h"]
    ay = np.atleast_1d(np.asarray(ay, float)).ravel()
    ax = np.broadcast_to(np.atleast_1d(np.asarray(ax, float)).ravel(), ay.shape)
    V = np.broadcast_to(np.atleast_1d(np.asarray(V, float)).ravel(), ay.shape) * np.ones_like(ay)

    Fzf = m * g * lr / L / 2
    Fzr = m * g * lf / L / 2
    Fa = 0.5 * v["rho"] * v["ClA"] * V**2
    Fa_f = Fa * v["aeroBal"] / 2
    Fa_r = Fa * (1 - v["aeroBal"]) / 2
    dX = m * ax * h / L / 2
    hra = v["hrcf"] + (v["hrcr"] - v["hrcf"]) * lf / L
    dYf = m * ay / v["tf"] * (lr / L * v["hrcf"] + v["chi_f"] * (h - hra))
    dYr = m * ay / v["tr"] * (lf / L * v["hrcr"] + (1 - v["chi_f"]) * (h - hra))
    Fz = np.column_stack([Fzf + Fa_f - dX - dYf,
                          Fzf + Fa_f - dX + dYf,
                          Fzr + Fa_r + dX - dYr,
                          Fzr + Fa_r + dX + dYr])
    return np.maximum(Fz, 0.0)


def _side_loads(Kp, A, J, Mz):
    a = A - Kp
    e = J - A
    e = e / np.sqrt(np.sum(e**2, axis=1))[:, None]
    arm = a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]
    T = -Mz / arm
    Fr = -T * e[:, 1]
    return T, Fr, arm


def steering_loads(P: dict, K: dict, MzL, MzR, thetaDot=None) -> dict:
    MzL = np.atleast_1d(np.asarray(MzL, float)).ravel()
    MzR = np.atleast_1d(np.asarray(MzR, float)).ravel()
    if thetaDot is None:
        thetaDot = np.zeros_like(MzL)
    thetaDot = np.atleast_1d(np.asarray(thetaDot, float)).ravel()
    St = P["steer"]
    TL, FrL, armL = _side_loads(K["KL"], K["AL"], K["JL"], MzL)
    TR, FrR, armR = _side_loads(K["KR"], K["AR"], K["JR"], MzR)
    Frack = FrL + FrR
    Tsw0 = -Frack * St["rackSign"] * St["rp"]
    drv = Tsw0 * thetaDot >= 0
    Tsw = np.where(drv, Tsw0 / St["eta"], Tsw0 * St["eta"])
    return {"TL": TL, "TR": TR, "FrL": FrL, "FrR": FrR, "Frack": Frack,
            "Tsw": Tsw, "Tsw_ideal": Tsw0, "armL": armL, "armR": armR}
