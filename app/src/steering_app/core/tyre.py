"""Magic Formula 5.2 pure side slip: port of ``mf_tyre_lateral.m`` (eqs 46-71)
and ``read_tir.m``."""
from __future__ import annotations

import math
import re

import numpy as np

EPS = np.finfo(float).eps  # == MATLAB eps


def mf_tyre_lateral(T: dict, alpha, Fz, gam=0.0, return_out: bool = False):
    """Return (Fy0, Mz0) or (Fy0, Mz0, out). Arguments broadcast like MATLAB."""
    s = -1.0 if T.get("ISO_W_SIGN", False) else 1.0
    alpha = s * np.asarray(alpha, float)
    Fz = np.maximum(np.asarray(Fz, float), 0.0)
    gam = np.asarray(gam, float)

    Fz0 = T["FNOMIN"]
    R0 = T["UNLOADED_RADIUS"]
    Fz0p = Fz0 * T["LFZO"]
    dfz = (Fz - Fz0p) / Fz0p
    gy = gam * T["LGAY"]
    SHy = (T["PHY1"] + T["PHY2"] * dfz) * T["LHY"] + T["PHY3"] * gy
    SVy = Fz * ((T["PVY1"] + T["PVY2"] * dfz) * T["LVY"]
                + (T["PVY3"] + T["PVY4"] * dfz) * gy) * T["LMUY"]
    ay = alpha + SHy
    Cy = T["PCY1"] * T["LCY"]
    Ky = (abs(T["PKY1"]) * Fz0p * np.sin(2 * np.arctan(Fz / (T["PKY2"] * Fz0p)))
          * (1 - T["PKY3"] * np.abs(gy)) * T["LKY"])
    muy = (T["PDY1"] + T["PDY2"] * dfz) * (1 - T["PDY3"] * gy**2) * T["LMUY"]
    Dy = muy * Fz
    By = Ky / (Cy * Dy + EPS)
    Ey = (T["PEY1"] + T["PEY2"] * dfz) * (1 - (T["PEY3"] + T["PEY4"] * gy) * np.sign(ay)) * T["LEY"]
    Ey = np.minimum(Ey, 1.0)
    Fy0 = Dy * np.sin(Cy * np.arctan(By * ay - Ey * (By * ay - np.arctan(By * ay)))) + SVy

    gz = gam * T["LGAZ"]
    Ct = T["QCZ1"]
    SHt = T["QHZ1"] + T["QHZ2"] * dfz + (T["QHZ3"] + T["QHZ4"] * dfz) * gz
    SHf = SHy + SVy / (Ky + EPS)
    ar = alpha + SHf
    at = alpha + SHt
    Bt = ((T["QBZ1"] + T["QBZ2"] * dfz + T["QBZ3"] * dfz**2)
          * (1 + T["QBZ4"] * gz + T["QBZ5"] * np.abs(gz)) * T["LKY"] / T["LMUY"])
    Br = T["QBZ9"] * T["LKY"] / T["LMUY"] + T["QBZ10"] * By * Cy
    Dt = (Fz * (T["QDZ1"] + T["QDZ2"] * dfz) * (1 + T["QDZ3"] * gz + T["QDZ4"] * gz**2)
          * (R0 / Fz0p) * T["LTR"])
    Dr = Fz * ((T["QDZ6"] + T["QDZ7"] * dfz) * T["LRES"]
               + (T["QDZ8"] + T["QDZ9"] * dfz) * gz) * R0 * T["LMUY"]
    Et = ((T["QEZ1"] + T["QEZ2"] * dfz + T["QEZ3"] * dfz**2)
          * (1 + (T["QEZ4"] + T["QEZ5"] * gz) * (2 / math.pi) * np.arctan(Bt * Ct * at)))
    Et = np.minimum(Et, 1.0)
    Mzr = Dr * np.cos(np.arctan(Br * ar)) * np.cos(alpha)
    t = Dt * np.cos(Ct * np.arctan(Bt * at - Et * (Bt * at - np.arctan(Bt * at)))) * np.cos(alpha)
    Mz0 = -t * Fy0 + Mzr

    if s < 0:
        Fy0, Mz0 = -Fy0, -Mz0
    if return_out:
        out = {"t": t, "Mzr": Mzr, "Dy": Dy, "By": By, "Cy": Cy, "Ey": Ey, "Ky": Ky,
               "SHy": SHy, "SVy": SVy, "dfz": dfz}
        return Fy0, Mz0, out
    return Fy0, Mz0


_TIR_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([-+0-9.eEdD]+)\s*$")


def read_tir(path: str, base: dict) -> dict:
    """Read a Pacejka .tir file (port of read_tir.m). Missing keys from ``base``."""
    T = dict(base)
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            ln = re.split(r"[$!]", raw, maxsplit=1)[0].strip()
            if not ln or ln.startswith("["):
                continue
            m = _TIR_LINE.match(ln)
            if not m:
                continue
            try:
                val = float(m.group(2).lower().replace("d", "e"))
            except ValueError:
                continue
            if not math.isnan(val):
                T[m.group(1).upper()] = val
    T["name"] = path
    T["ISO_W_SIGN"] = bool(T.get("PKY1", 0.0) < 0)
    return T
