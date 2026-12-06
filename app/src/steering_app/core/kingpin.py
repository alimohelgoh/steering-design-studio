"""Kingpin geometry and moments: port of ``kingpin_geometry.m``,
``kingpin_moments.m`` and ``kingpin_moments_paper.m`` (paper §3.1-3.4)."""
from __future__ import annotations

import math

import numpy as np


class ModelInputError(ValueError):
    """Raised for inputs the original model rejects (same conditions as MATLAB)."""


def kingpin_geometry(kp: dict) -> dict:
    lam = math.radians(kp["kpi_deg"])
    ups = math.radians(kp["caster_deg"])
    if lam < 0 or ups < 0:
        raise ModelInputError(
            "Kingpin inclination and caster must be positive.")
    G = {"lambda": lam, "upsilon": ups}
    G["n"] = kp["r"] * math.tan(ups) + kp["dx"]
    G["rs"] = kp["dy"] - kp["r"] * math.tan(lam)
    G["alphaM"] = math.atan2(G["n"], G["rs"])
    G["lM"] = math.hypot(G["n"], G["rs"])
    G["betaZ"] = math.atan(math.sqrt(math.tan(ups) ** 2 + math.tan(lam) ** 2))
    uL = np.array([-math.tan(ups), -math.tan(lam), 1.0])
    uR = np.array([-math.tan(ups), math.tan(lam), 1.0])
    G["uL"] = uL / np.linalg.norm(uL)
    G["uR"] = uR / np.linalg.norm(uR)
    G["rL0"] = np.array([-G["n"], G["rs"], 0.0])
    G["rR0"] = np.array([-G["n"], -G["rs"], 0.0])
    return G


def kingpin_moments(G: dict, side: str, delta, Fx, Fy, Fz, Mz) -> dict:
    """Exact moments about the kingpin axis (planar equivalent M.Z = KP/u_z)."""
    delta = np.atleast_1d(np.asarray(delta, float)).ravel()
    n = delta.size

    def col(x):
        return np.broadcast_to(np.atleast_1d(np.asarray(x, float)).ravel(), (n,)).copy()

    Fx, Fy, Fz, Mz = col(Fx), col(Fy), col(Fz), col(Mz)
    s_ = side.upper()
    if s_ == "L":
        u, r0 = G["uL"], G["rL0"]
    elif s_ == "R":
        u, r0 = G["uR"], G["rR0"]
    else:
        raise ValueError("side must be 'L' or 'R'.")

    c = np.cos(delta)[:, None]
    s = np.sin(delta)[:, None]
    uxr0 = np.cross(u, r0)
    r = r0 * c + uxr0 * s + (u * (u @ r0)) * (1 - c)

    z = np.zeros(n)
    FV = np.column_stack([z, z, Fz])
    Ft = np.column_stack([Fx * c[:, 0], Fx * s[:, 0], z])
    Fl = np.column_stack([-Fy * s[:, 0], Fy * c[:, 0], z])
    M = {
        "V": np.cross(r, FV) @ u,
        "t": np.cross(r, Ft) @ u,
        "l": np.cross(r, Fl) @ u,
        "tyre": u[2] * Mz,
    }
    M["KP"] = M["V"] + M["t"] + M["l"] + M["tyre"]
    M["Z"] = M["KP"] / u[2]
    M["r"] = r
    return M


def kingpin_moments_paper(G: dict, phi, psi, Fz, Ft, Fl, Mz0) -> dict:
    """Paper eqs (17)-(45), (72)-(73) for a RIGHT turn (reference formulation).

    Fz, Ft, Fl, Mz0 are (n x 2) arrays with columns [right, left].
    """
    phi = np.atleast_1d(np.asarray(phi, float)).ravel()
    psi = np.atleast_1d(np.asarray(psi, float)).ravel()
    Fz, Ft, Fl, Mz0 = (np.atleast_2d(np.asarray(a, float)) for a in (Fz, Ft, Fl, Mz0))
    lam, ups, aM, lM, bZ = G["lambda"], G["upsilon"], G["alphaM"], G["lM"], G["betaZ"]

    with np.errstate(divide="ignore", invalid="ignore"):
        dpd = lM * np.sin(aM + psi) / math.tan(ups)
        bpd = lM * np.cos(aM + psi) + dpd * math.tan(lam)
        thd = np.arctan(dpd / (bpd * np.sin(aM + psi)))
        dpl = lM * np.sin(aM - phi) / math.tan(ups)
        bpl = lM * np.cos(aM - phi) + dpl * math.tan(lam)
        thl = np.arctan(dpl / (bpl * np.sin(aM - phi)))

    d, l = {}, {}
    d["V"] = Fz[:, 0] * np.cos(thd) * lM * math.cos(bZ)
    l["V"] = -np.sign(bpl) * Fz[:, 1] * np.cos(thl) * lM * math.cos(bZ)
    d["t"] = Ft[:, 0] * np.cos(aM + psi) * np.cos(np.pi / 2 - thd) * lM * math.cos(bZ)
    l["t"] = -Ft[:, 1] * np.cos(aM - phi) * np.cos(np.pi / 2 - thl) * lM * math.cos(bZ)
    d["l"] = Fl[:, 0] * np.sin(aM + psi) * np.cos(np.pi / 2 - thd) * lM * math.cos(bZ)
    l["l"] = Fl[:, 1] * np.sin(aM - phi) * np.cos(np.pi / 2 - thl) * lM * math.cos(bZ)
    d["tyre"] = Mz0[:, 0]
    l["tyre"] = Mz0[:, 1]
    d["Z"] = d["V"] + d["t"] + d["l"] + d["tyre"]
    l["Z"] = l["V"] + l["t"] + l["l"] + l["tyre"]
    return {"d": d, "l": l}
