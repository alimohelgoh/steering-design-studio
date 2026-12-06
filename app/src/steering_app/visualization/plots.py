"""Engineering figures in scientific-paper style.

Each builder draws one figure and returns (title, message) for the figure
legend.  The message states what the figure shows, computed from the
results.  Plotted data come only from the model result.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np
from matplotlib.figure import Figure

from ..core.tyre import mf_tyre_lateral
from .style import GREY, INK, Plot, PlotStyle, fmt

DEG = np.degrees


@dataclass
class PlotSpec:
    id: str
    group: str
    title: str
    builder: Callable


# ------------------------------------------------------------- kinematics
def p_inner_outer(p: Plot, res):
    A = res.A
    p.line(A["outer_deg"], A["inner_deg"], "Linkage", label_at="end")
    p.line(A["outer_deg"], A["innerAck_deg"], "Ackermann", label_at="end")
    p.line(A["outer_deg"], A["outer_deg"], "Parallel", label_at="end")
    p.finish("Outer road-wheel angle (°)", "Inner road-wheel angle (°)")
    return ("Inner against outer road-wheel angle",
            f"At full lock the inner wheel turns {fmt(A['inner_lock_deg'])}° when the outer wheel turns "
            f"{fmt(A['outer_lock_deg'])}°, which is {fmt(A['pctAck_lock'], 0)} % Ackermann.")


def p_pct_ack(p: Plot, res):
    A = res.A
    ok = np.isfinite(A["pctAck"])
    p.line(A["outer_deg"][ok], A["pctAck"][ok])
    p.ref(res.P["design"]["ackermannTarget"], "Target")
    p.finish("Outer road-wheel angle (°)", "Ackermann (%)")
    v = A["pctAck"][ok]
    return ("Ackermann percentage over the steering range",
            f"The linkage gives between {fmt(np.min(v), 0)} and {fmt(np.max(v), 0)} % Ackermann "
            f"against a target of {fmt(res.P['design']['ackermannTarget'], 0)} %.")


def p_ratio(p: Plot, res):
    A = res.A
    p.line(A["theta_deg"], A["ratio"])
    p.finish("Steering-wheel angle (°)", "Overall steering ratio")
    return ("Overall steering ratio",
            f"The ratio changes from {fmt(A['ratio'][1], 2)}:1 on centre to {fmt(A['ratio'][-1], 2)}:1 at full lock.")


def p_plan(p: Plot, res):
    A = res.A
    ax = p.ax

    def draw(K, col, lw, ls, label):
        pts = [K["KL"], K["AL"][0], K["JL"][0], K["JR"][0], K["AR"][0], K["KR"]]
        ln, = ax.plot([q[1] for q in pts], [q[0] for q in pts], ls, color=col, lw=lw, zorder=3)
        ln.set_gid(label)
        ax.plot([K["KL"][1], K["KR"][1]], [K["KL"][0], K["KR"][0]], "o", color=col, ms=4, zorder=4)
        return ln

    K0 = A["Kcentre"]
    ax.plot([K0["KL"][1], K0["KR"][1]], [0, 0], color=GREY, lw=0.6, ls=(0, (2, 2)))
    l1 = draw(A["Kcentre"], GREY, 1.4, "-", "Straight ahead")
    l2 = draw(A["Klock"], INK, 1.8, "-", "Full left lock")
    ax.invert_xaxis()
    ax.set_ylim(-0.3, 0.15) if res.P["steer"]["layout"].lower() == "rear" else ax.set_ylim(-0.15, 0.3)
    p.finish("Lateral position (m)", "Longitudinal position (m)", equal=True, locate=False)
    pos = "behind" if res.P["steer"]["layout"].lower() == "rear" else "ahead of"
    return ("Plan view of the steering linkage, to scale",
            f"Grey: straight ahead. Black: full left lock. The rack is {pos} the front axle; "
            "positive lateral position is to the left.")


# ------------------------------------------------------------------ tyre
def _tyre(p: Plot, res, which):
    a = np.radians(np.linspace(-12, 12, 241))
    T = res.P["tyreFront"]
    peaks = []
    for k, fz in enumerate((500, 750, 1000, 1250)):
        Fy, Mz = mf_tyre_lateral(T, a, fz, 0.0)
        y = Fy if which == "Fy" else -Mz
        xpk = DEG(a)[np.argmax(y)]
        p.line(DEG(a), y, f"{fz} N", label_at=(8.0 if which == "Fy" else ("on", 6.2)))
        peaks.append((fz, np.max(np.abs(y)), xpk))
    if which == "Fy":
        p.finish("Slip angle (°)", "Lateral force (N)")
        return ("Lateral force of the front tyre at four vertical loads",
                f"Peak lateral force rises from {fmt(peaks[0][1], 0)} N at 500 N load to "
                f"{fmt(peaks[-1][1], 0)} N at 1250 N load.")
    p.finish("Slip angle (°)", "Self-aligning torque (N·m)")
    return ("Self-aligning torque of the front tyre at four vertical loads",
            f"The torque peaks at about {fmt(peaks[-1][2], 1)}° slip, reaching {fmt(peaks[-1][1], 0)} N·m "
            "at 1250 N load. Positive torque opposes positive slip.")


def p_tyre_fy(p, res):
    return _tyre(p, res, "Fy")


def p_tyre_mz(p, res):
    return _tyre(p, res, "Mz")


# ------------------------------------------------------------- manoeuvre
def _man_text(res):
    m = res.P["man"]
    kinds = {"paper": "a ramp, hold and return", "sine": "a sine", "ramp": "a slow ramp"}
    return f"{kinds.get(m['type'], m['type'])} steering input of {fmt(m['amp_deg'], 0)}° at {fmt(3.6 * m['V'], 0)} km/h"


def p_input(p: Plot, res):
    R = res.R
    p.line(R["t"], DEG(R["theta"]))
    p.finish("Time (s)", "Steering-wheel angle (°)")
    return ("Steering-wheel input", f"The vehicle is driven with {_man_text(res)}. Negative angles steer right.")


def p_angles(p: Plot, res):
    R = res.R
    tm = float(R["t"][np.argmin(R["delta"][:, 0])]) if res.P["man"]["amp_deg"] < 0 else \
        float(R["t"][np.argmax(R["delta"][:, 0])])
    t_end = float(R["t"][-1])
    p.line(R["t"], DEG(R["delta"][:, 0]), "Steer, left", label_at=min(tm + 0.35, t_end))
    p.line(R["t"], DEG(R["delta"][:, 1]), "Steer, right", label_at=min(tm + 0.35, t_end))
    p.line(R["t"], DEG(R["alpha"][:, 0]), "Slip, left", label_at=max(tm - 0.45, 0.0))
    p.line(R["t"], DEG(R["alpha"][:, 1]), "Slip, right", label_at=max(tm - 0.45, 0.0))
    p.finish("Time (s)", "Angle (°)")
    a = np.max(np.abs(DEG(R["alpha"][:, :2])))
    return ("Road-wheel steer angles and slip angles of the front wheels",
            f"Slip angles reach {fmt(a)}° during the manoeuvre.")


def p_loads(p: Plot, res):
    R = res.R
    for k, lab in enumerate(("Front left", "Front right", "Rear left", "Rear right")):
        p.line(R["t"], R["Fz"][:, k], lab)
    p.finish("Time (s)", "Vertical load (N)")
    i = int(np.argmax(np.max(R["Fz"][:, :2], axis=0)))
    return ("Vertical wheel loads",
            f"Lateral load transfer raises the {'left' if i == 0 else 'right'} front wheel load to "
            f"{fmt(np.max(R['Fz'][:, :2]), 0)} N.")


def p_ay(p: Plot, res):
    R = res.R
    p.line(R["t"], R["ay"] / res.P["veh"]["g"])
    p.finish("Time (s)", "Lateral acceleration (g)")
    return ("Lateral acceleration", f"The peak lateral acceleration is {fmt(np.max(np.abs(R['ay'])) / res.P['veh']['g'], 2)} g.")


# --------------------------------------------------------- steering loads
def p_rack(p: Plot, res):
    R = res.R
    p.line(R["t"], R["S"]["FrL"], "Left wheel")
    p.line(R["t"], R["S"]["FrR"], "Right wheel")
    p.line(R["t"], R["S"]["Frack"], "Total", emphasis=True)
    p.finish("Time (s)", "Rack force (N)")
    return ("Rack force from each front wheel",
            f"The peak total rack force is {fmt(res.C['rack']['Fmax'], 0)} N, of which up to "
            f"{fmt(res.C['rack']['FmaxL'], 0)} N comes from the left wheel. Positive force pushes the rack to the left.")


def p_tierod(p: Plot, res):
    R = res.R
    p.line(R["t"], R["S"]["TL"], "Left")
    p.line(R["t"], R["S"]["TR"], "Right")
    p.finish("Time (s)", "Tie-rod axial force (N)")
    return ("Tie-rod axial forces",
            f"The highest compression is {fmt(res.C['tieRod']['Tmax_compression'], 0)} N and the highest tension "
            f"{fmt(res.C['tieRod']['Tmax_tension'], 0)} N. Tension is positive.")


def p_tsw(p: Plot, res):
    R = res.R
    lim = res.P["design"]["TswMax"]
    p.line(R["t"], R["S"]["Tsw"], name="Steering-wheel torque")
    p.ref(lim, "Limit")
    p.ref(-lim, "Limit")
    p.finish("Time (s)", "Steering-wheel torque (N·m)")
    ok = res.C["Tsw_ok"]
    return ("Steering-wheel torque during the manoeuvre",
            f"The peak torque of {fmt(res.C['Tsw_max'], 1)} N·m is {'within' if ok else 'above'} the "
            f"{fmt(lim, 0)} N·m limit. Positive torque turns the wheel anticlockwise.")


def p_tsw_angle(p: Plot, res):
    R = res.R
    p.line(np.abs(DEG(R["theta"])), np.abs(R["S"]["Tsw"]), name="Torque")
    p.finish("Steering-wheel angle, magnitude (°)", "Steering-wheel torque, magnitude (N·m)")
    return ("Steering-wheel torque against steering-wheel angle",
            "The loop between steering in and steering out is caused by the vehicle's dynamic response.")


# --------------------------------------------------------------- moments
def _contrib(p: Plot, res, side):
    R = res.R
    M = R["ML"] if side == "L" else R["MR"]
    uz = res.P["kpg"]["uL"][2] if side == "L" else res.P["kpg"]["uR"][2]
    p.line(R["t"], M["V"] / uz, "Vertical force", idx=4)
    p.line(R["t"], M["t"] / uz, "Longitudinal force", idx=1)
    p.line(R["t"], M["l"] / uz, "Lateral force", idx=2)
    p.line(R["t"], M["tyre"] / uz, "Tyre torque", idx=3)
    p.line(R["t"], M["Z"], "Total", emphasis=True)
    p.finish("Time (s)", "Moment about steering axis (N·m)")
    shares = {k: np.max(np.abs(M[k])) for k in ("V", "t", "l", "tyre")}
    top = max(shares, key=shares.get)
    names = {"V": "vertical force", "t": "longitudinal force", "l": "lateral force", "tyre": "tyre self-aligning torque"}
    name = "left" if side == "L" else "right"
    return (f"Moments about the {name} steering axis by source",
            f"The largest contribution comes from the {names[top]}. Positive moments act anticlockwise.")


def p_contrib_L(p, res):
    return _contrib(p, res, "L")


def p_contrib_R(p, res):
    return _contrib(p, res, "R")


def p_method(p: Plot, res):
    R = res.R
    mask = R["paper"]["mask"]
    if not np.any(mask):
        p.ax.text(0.5, 0.5, "No right-turn samples in this manoeuvre.", ha="center", va="center",
                  transform=p.ax.transAxes, color=GREY)
        p.finish("Time (s)", "Moment about vertical axis (N·m)")
        return ("Kingpin moments, 3-D model and planar projection method",
                "The planar projection method applies to right turns only.")

    def m(a):
        a = np.array(a, float)
        a[~mask] = np.nan
        return a
    p.line(R["t"], m(R["ML"]["Z"]), "Left, 3-D", idx=0)
    p.line(R["t"], m(R["paper"]["M"]["l"]["Z"]), "Left, planar", idx=1)
    p.line(R["t"], m(R["MR"]["Z"]), "Right, 3-D", idx=4)
    p.line(R["t"], m(R["paper"]["M"]["d"]["Z"]), "Right, planar", idx=2)
    p.finish("Time (s)", "Moment about vertical axis (N·m)")
    return ("Kingpin moments from the 3-D model and the planar projection method",
            f"The methods differ by {fmt(R['paper']['devL_pct'], 0)} % on the left wheel and "
            f"{fmt(R['paper']['devR_pct'], 0)} % on the right wheel, on average. Positive moments resist the right turn.")


# ------------------------------------------------------------ both ways
def p_sine_tsw(p: Plot, res):
    R2 = res.R2
    p.line(R2["t"], R2["S"]["Tsw"], name="Steering-wheel torque")
    p.finish("Time (s)", "Steering-wheel torque (N·m)")
    return ("Steering-wheel torque for a sine steering input",
            f"Left and right turns give peaks of {fmt(np.max(R2['S']['Tsw']), 1)} and "
            f"{fmt(np.min(R2['S']['Tsw']), 1)} N·m.")


def p_sine_loop(p: Plot, res):
    R2 = res.R2
    p.line(DEG(R2["theta"]), R2["S"]["Tsw"], name="Torque")
    p.finish("Steering-wheel angle (°)", "Steering-wheel torque (N·m)")
    return ("Steering-wheel torque against angle for a sine steering input",
            "The response is symmetric for left and right turns.")


def p_sine_rack(p: Plot, res):
    R2 = res.R2
    p.line(R2["t"], R2["S"]["FrL"], "Left wheel")
    p.line(R2["t"], R2["S"]["FrR"], "Right wheel")
    p.finish("Time (s)", "Rack force (N)")
    return ("Rack force from each front wheel for a sine steering input",
            f"The peak total rack force is {fmt(res.C2['rack']['Fmax'], 0)} N.")


PLOTS: list[PlotSpec] = [
    PlotSpec("inner_outer", "Kinematics", "Inner and outer wheel angles", p_inner_outer),
    PlotSpec("pct_ack", "Kinematics", "Ackermann percentage", p_pct_ack),
    PlotSpec("ratio", "Kinematics", "Steering ratio", p_ratio),
    PlotSpec("plan", "Kinematics", "Plan view of linkage", p_plan),
    PlotSpec("tyre_fy", "Tyre", "Lateral force", p_tyre_fy),
    PlotSpec("tyre_mz", "Tyre", "Self-aligning torque", p_tyre_mz),
    PlotSpec("input", "Manoeuvre", "Steering-wheel input", p_input),
    PlotSpec("angles", "Manoeuvre", "Steer and slip angles", p_angles),
    PlotSpec("loads", "Manoeuvre", "Wheel loads", p_loads),
    PlotSpec("ay", "Manoeuvre", "Lateral acceleration", p_ay),
    PlotSpec("rack", "Steering loads", "Rack force", p_rack),
    PlotSpec("tierod", "Steering loads", "Tie-rod forces", p_tierod),
    PlotSpec("tsw", "Steering loads", "Steering-wheel torque", p_tsw),
    PlotSpec("tsw_angle", "Steering loads", "Torque against angle", p_tsw_angle),
    PlotSpec("contrib_L", "Kingpin moments", "Left wheel by source", p_contrib_L),
    PlotSpec("contrib_R", "Kingpin moments", "Right wheel by source", p_contrib_R),
    PlotSpec("method", "Kingpin moments", "3-D and planar methods", p_method),
    PlotSpec("sine_tsw", "Both directions", "Sine steer torque", p_sine_tsw),
    PlotSpec("sine_loop", "Both directions", "Torque against angle", p_sine_loop),
    PlotSpec("sine_rack", "Both directions", "Sine steer rack force", p_sine_rack),
]


def figure_number(spec: PlotSpec) -> int:
    return PLOTS.index(spec) + 1


def build_figure(spec: PlotSpec, res, fig: Figure | None = None, size=(5.5, 5.0), dpi=100,
                 style: PlotStyle | None = None):
    """Draw one figure.  Returns (figure, title, message)."""
    style = style or PlotStyle()
    if fig is None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        fig = Figure(figsize=size, dpi=dpi, layout="constrained")
        FigureCanvasAgg(fig)
    elif fig.get_layout_engine() is None:
        fig.set_layout_engine("constrained")
    fig.clear()
    fig.set_facecolor("white")
    fig.get_layout_engine().set(w_pad=0.1, h_pad=0.1)
    p = Plot(fig, style)
    try:
        fig.canvas.draw_idle()
    except Exception:  # noqa: BLE001
        pass
    title, message = spec.builder(p, res)
    return fig, title, message


def legend_text(spec: PlotSpec, title: str, message: str) -> str:
    return f"Figure {figure_number(spec)}. {title}. {message}"
