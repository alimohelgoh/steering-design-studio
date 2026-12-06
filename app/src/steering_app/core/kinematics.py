"""Steering-trapezoid kinematics: port of ``steering_kinematics.m`` and
``trapezoid_paper.m`` (paper §2, eqs 1-14)."""
from __future__ import annotations

import numpy as np


def _wrap(a):
    return np.mod(a + np.pi, 2 * np.pi) - np.pi


def _solve_side(Kp, a0, J, J0, ls, p):
    theta0 = np.arctan2(a0[1], a0[0])
    w0 = Kp - J0
    c0 = (ls**2 - np.sum(w0**2) - p**2) / (2 * p * np.linalg.norm(w0))
    phi0 = np.arctan2(w0[1], w0[0])
    cand = _wrap(phi0 - theta0 + np.array([1.0, -1.0]) * np.arccos(max(-1.0, min(1.0, c0))))
    ib = int(np.argmin(np.abs(cand)))          # first minimum, as MATLAB min
    sgn = 1.0 if ib == 0 else -1.0

    w = Kp - J                                  # n x 2
    nw = np.sqrt(np.sum(w**2, axis=1))
    c = (ls**2 - nw**2 - p**2) / (2 * p * nw)
    ok = np.abs(c) <= 1
    c = np.clip(c, -1.0, 1.0)
    phi = np.arctan2(w[:, 1], w[:, 0])
    delta = _wrap(phi - theta0 + sgn * np.arccos(c))
    delta = np.where(ok, delta, np.nan)
    return delta, ok


def steering_kinematics(P: dict, u) -> dict:
    """Road-wheel angles for rack displacement u [m] (+ towards +y = left).

    Returns dict with dL, dR (rad, + = left), KL, KR, AL, AR, JL, JR, ls, valid.
    """
    S = P["steer"]
    u = np.atleast_1d(np.asarray(u, dtype=float)).ravel()
    p, g, b0, d, h = S["p"], S["gamma"], S["b0"], S["d"], S["h"]

    if S["layout"].lower() == "rear":
        sx, so = -1.0, -1.0
    else:
        sx, so = 1.0, 1.0

    KL = np.array([0.0, b0 / 2])
    KR = np.array([0.0, -b0 / 2])
    aL0 = p * np.array([sx * np.cos(g), so * np.sin(g)])
    aR0 = p * np.array([sx * np.cos(g), -so * np.sin(g)])
    JL0 = np.array([sx * d, h / 2])
    JR0 = np.array([sx * d, -h / 2])
    ls = float(np.linalg.norm(KL + aL0 - JL0))

    JL = np.column_stack([sx * d * np.ones_like(u), h / 2 + u])
    JR = np.column_stack([sx * d * np.ones_like(u), -h / 2 + u])

    dL, okL = _solve_side(KL, aL0, JL, JL0, ls, p)
    dR, okR = _solve_side(KR, aR0, JR, JR0, ls, p)

    tL = np.arctan2(aL0[1], aL0[0])
    tR = np.arctan2(aR0[1], aR0[0])
    AL = KL + np.column_stack([p * np.cos(tL + dL), p * np.sin(tL + dL)])
    AR = KR + np.column_stack([p * np.cos(tR + dR), p * np.sin(tR + dR)])
    return {"dL": dL, "dR": dR, "KL": KL, "KR": KR, "AL": AL, "AR": AR,
            "JL": JL, "JR": JR, "ls": ls, "valid": okL & okR}


def trapezoid_paper(P: dict, phi):
    """Closed-form outer -> inner wheel angle, right turn (paper eqs 1-14)."""
    S = P["steer"]
    b0, h, d, p, g, ls = S["b0"], S["h"], S["d"], S["p"], S["gamma"], S["ls"]
    phi = np.atleast_1d(np.asarray(phi, dtype=float)).ravel()
    if S["layout"].lower() == "rear":
        alpha = np.arcsin((d - p * np.cos(g - phi)) / ls)
        x = b0 - p * np.sin(g - phi) - ls * np.cos(alpha) - h
        c = np.sqrt(x**2 + d**2)
        beta = np.arctan2(d, x)
        delta = np.arccos((c**2 + p**2 - ls**2) / (2 * c * p))
        psi = np.pi / 2 - beta - delta - g
    else:
        alpha = np.arcsin((d - p * np.cos(-g + phi)) / ls)
        x = b0 - p * np.sin(-g + phi) - ls * np.cos(alpha) - h
        c = np.sqrt(x**2 + d**2)
        beta = np.arctan2(d, x)
        delta = np.arccos((c**2 + p**2 - ls**2) / (2 * c * p))
        psi = beta + delta - g - np.pi / 2
    return np.abs(psi)
