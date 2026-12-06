"""Vehicle model and manoeuvre simulation: port of ``steer_profile.m``,
``evaluate_vehicle.m`` and ``simulate_maneuver.m`` (paper §4)."""
from __future__ import annotations

import math

import numpy as np
from scipy.integrate import solve_ivp

from .kingpin import kingpin_moments
from .kinematics import steering_kinematics
from .loads import steering_loads, wheel_loads
from .tyre import mf_tyre_lateral


class CancelledError(Exception):
    """Raised when the user cancels a running analysis."""


TOGGLE_WARNING = ("Steering linkage beyond toggle position - reduce input or travel.")


def steer_profile(t, man: dict):
    """Steering-wheel angle [rad] and rate [rad/s]."""
    A = math.radians(man["amp_deg"])
    t = np.atleast_1d(np.asarray(t, float)).ravel()
    th = np.zeros_like(t)
    thDot = np.zeros_like(t)
    typ = man["type"].lower()
    if typ == "paper":
        t1 = man["tRise"]
        t2 = t1 + man["tHold"]
        t3 = t2 + man["tFall"]
        i1 = t < t1
        th[i1] = A * 0.5 * (1 - np.cos(np.pi * t[i1] / t1))
        thDot[i1] = A * 0.5 * np.pi / t1 * np.sin(np.pi * t[i1] / t1)
        i2 = (t >= t1) & (t < t2)
        th[i2] = A
        i3 = (t >= t2) & (t < t3)
        tau = t[i3] - t2
        th[i3] = A * 0.5 * (1 + np.cos(np.pi * tau / man["tFall"]))
        thDot[i3] = -A * 0.5 * np.pi / man["tFall"] * np.sin(np.pi * tau / man["tFall"])
    elif typ == "sine":
        w = 2 * np.pi * man["freq"]
        th = A * np.sin(w * t)
        thDot = A * w * np.cos(w * t)
    elif typ == "ramp":
        th = A * np.minimum(t / man["tEnd"], 1.0)
        thDot = A / man["tEnd"] * (t < man["tEnd"]).astype(float)
    else:
        raise ValueError(f'Unknown manoeuvre type "{man["type"]}".')
    return th, thDot


def evaluate_vehicle(t, x, P: dict, full: bool = True, warnings_out: set | None = None) -> dict:
    """Vehicle + steering state.  ``full=False`` skips the steering-load
    post-processing (not needed by the equations of motion)."""
    t = np.atleast_1d(np.asarray(t, float)).ravel()
    x = np.atleast_2d(np.asarray(x, float))
    n = t.size
    v = P["veh"]
    vx = P["man"]["V"]
    vy, r, ayf = x[:, 0], x[:, 1], x[:, 2]

    th, thDot = steer_profile(t, P["man"])
    u = P["steer"]["rackSign"] * P["steer"]["rp"] * th
    K = steering_kinematics(P, u)
    if warnings_out is not None and not np.all(K["valid"]):
        warnings_out.add(TOGGLE_WARNING)
    z = np.zeros(n)
    delta = np.column_stack([K["dL"], K["dR"], z, z])

    xw = np.array([v["lf"], v["lf"], -v["lr"], -v["lr"]])
    yw = np.array([v["tf"] / 2, -v["tf"] / 2, v["tr"] / 2, -v["tr"] / 2])
    vxw = vx - r[:, None] * yw
    vyw = vy[:, None] + r[:, None] * xw
    alpha = delta - np.arctan2(vyw, vxw)

    Fz = wheel_loads(P, np.zeros(n), ayf, vx)
    cf = math.radians(P["kp"]["camber_f_deg"])
    cr = math.radians(P["kp"]["camber_r_deg"])
    gam = np.tile(np.array([cf, -cf, cr, -cr]), (n, 1))

    Fy = np.zeros((n, 4))
    Mz = np.zeros((n, 4))
    for i in range(2):
        Fy[:, i], Mz[:, i] = mf_tyre_lateral(P["tyreFront"], alpha[:, i], Fz[:, i], gam[:, i])
    for i in range(2, 4):
        Fy[:, i], Mz[:, i] = mf_tyre_lateral(P["tyreRear"], alpha[:, i], Fz[:, i], gam[:, i])

    Frr = -v["f_rr"] * Fz
    Fdrag = 0.5 * v["rho"] * v["CdA"] * vx**2
    c = np.cos(delta)
    s = np.sin(delta)
    FxReq = -v["m"] * vy * r
    FxRes = np.sum(Frr * c - Fy * s, axis=1) - Fdrag
    Ftr = FxReq - FxRes
    drive = v["drive"].upper()
    if drive == "RWD":
        kF = 0.0
    elif drive == "AWD":
        kF = v["awdFront"]
    else:
        raise ValueError("drive must be RWD or AWD")
    Fx = Frr + np.column_stack([kF / 2 * Ftr, kF / 2 * Ftr, (1 - kF) / 2 * Ftr, (1 - kF) / 2 * Ftr])

    FxV = Fx * c - Fy * s
    FyV = Fx * s + Fy * c
    SFy = np.sum(FyV, axis=1)
    SMz = np.sum(xw * FyV - yw * FxV, axis=1) + np.sum(Mz, axis=1)
    ay = SFy / v["m"]
    R = {"dx": np.column_stack([ay - vx * r, SMz / v["Iz"], (ay - ayf) / v["tau_lt"]])}
    if not full:
        return R

    G = P["kpg"]
    ML = kingpin_moments(G, "L", K["dL"], Fx[:, 0], Fy[:, 0], Fz[:, 0], Mz[:, 0])
    MR = kingpin_moments(G, "R", K["dR"], Fx[:, 1], Fy[:, 1], Fz[:, 1], Mz[:, 1])
    S = steering_loads(P, K, ML["Z"], MR["Z"], thDot)

    R.update({"t": t, "theta": th, "thetaDot": thDot, "u": u, "delta": delta,
              "alpha": alpha, "Fz": Fz, "Fy": Fy, "Fx": Fx, "Mz": Mz, "ay": ay,
              "ayf": ayf, "vy": vy, "r": r, "beta": np.arctan2(vy, vx), "K": K,
              "ML": ML, "MR": MR, "S": S})
    return R


def output_times(man: dict) -> np.ndarray:
    """Equivalent of MATLAB (0:dt:tEnd)'."""
    n = int(math.floor(man["tEnd"] / man["dt"] + 1e-10)) + 1
    return np.arange(n) * man["dt"]


def simulate_maneuver(P: dict, cancel=None, warnings_out: set | None = None) -> dict:
    """ODE45-equivalent integration (Dormand-Prince RK45, same tolerances)."""
    tOut = output_times(P["man"])

    def rhs(t, x):
        if cancel is not None and cancel():
            raise CancelledError()
        return evaluate_vehicle(t, x[None, :], P, full=False, warnings_out=warnings_out)["dx"][0]

    sol = solve_ivp(rhs, (tOut[0], tOut[-1]), np.zeros(3), method="RK45",
                    t_eval=tOut, rtol=1e-6, atol=1e-8, max_step=0.01)
    if not sol.success:
        raise RuntimeError(f"Vehicle simulation failed: {sol.message}")
    R = evaluate_vehicle(sol.t, sol.y.T, P, full=True, warnings_out=warnings_out)
    R["P"] = P
    return R
