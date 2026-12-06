"""Revised figures: colour plus line style plus markers, legends, 10 pt lettering, 129 mm wide.

Colours are the Okabe-Ito colour-blind-safe set; every curve also has its own line style and
marker, so the figures still read in black and white (Reviewer 1, comment 10; Reviewer 2, comment 4).
Lettering is 10 pt at the printed size (Reviewer 3, comment 8).
Data: MATLAB reference model run in GNU Octave 8.4.0 (res.json).
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image

OUT = "figures/"
os.makedirs(OUT, exist_ok=True)
MM = 1 / 25.4
W = 129 * MM            # 1.5 column
H = 92 * MM
K, BLUE, VERM, GREEN, ORANGE, PURPLE = "#000000", "#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
    "font.size": 10, "axes.labelsize": 10, "xtick.labelsize": 10, "ytick.labelsize": 10,
    "legend.fontsize": 10, "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "ps.fonttype": 42, "pdf.fonttype": 42,
    "legend.frameon": False, "legend.handlelength": 3.2, "lines.markersize": 5,
    "mathtext.fontset": "custom", "mathtext.rm": "Liberation Sans", "mathtext.it": "Liberation Sans:italic",
})
d = json.load(open("../reference_results/reference_results.json"))
D, S = d["D"], d["S"]
t = np.array(D["t"])


def save(fig, n):
    base = f"{OUT}Fig{n}"
    fig.savefig(base + ".eps", format="eps")
    fig.savefig(base + ".png", dpi=600)
    fig.savefig(base + "_t.png", dpi=600)
    Image.open(base + "_t.png").convert("RGB").save(base + ".tif", compression="tiff_lzw", dpi=(600, 600))
    os.remove(base + "_t.png")
    plt.close(fig)
    print("saved", n)


def ax_new(h=H):
    fig, ax = plt.subplots(figsize=(W, h), layout="constrained")
    return fig, ax


def line(ax, x, y, color, ls, marker, label, lw=1.6, every=None):
    ax.plot(x, y, color=color, ls=ls, lw=lw, marker=marker, markevery=every, label=label,
            mfc="white" if marker in ("o", "s", "^", "D") else color, mec=color, mew=1.2)


# ---------------------------------------------------------------- Fig 1 research workflow
def boxes(fig_w_mm, fig_h_mm, items, arrows, legend=None, fname=None):
    fig = plt.figure(figsize=(fig_w_mm * MM, fig_h_mm * MM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, fig_w_mm)
    ax.set_ylim(0, fig_h_mm)
    ax.axis("off")
    for (x, y, w, h, title, sub, fc, ls) in items:
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                    lw=0.9, ec="black", fc=fc, ls=ls, zorder=2))
        ax.text(x, y + (2.2 if sub else 0), title, ha="center", va="center", fontsize=10, fontweight="bold", zorder=3)
        if sub:
            ax.text(x, y - 2.6, sub, ha="center", va="center", fontsize=9, zorder=3)
    for (p0, p1, ls) in arrows:
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>,head_length=2.6,head_width=1.3", lw=0.9,
                                     color="black", ls=ls, shrinkA=0, shrinkB=0, mutation_scale=1, zorder=1))
    return fig, ax


LB, LG, LO = "#DCEBF7", "#DDF1E8", "#FBE9D3"      # light fills; text stays black (contrast > 15:1)
BW, BH = 76, 12
items = [
    (44, 152, BW, BH, "1  Review of the published model", "equations, assumptions and limitations of [6]", LB, "-"),
    (44, 132, BW, BH, "2  Re-implementation in MATLAB", "from the published equations, 22 files", LB, "-"),
    (44, 112, BW, BH, "3  Corrections", "typographical errors and one formulation error", LB, "-"),
    (44, 92, BW, BH, "4  Extensions", "both turn directions, 3-D moments, drivetrain", LB, "-"),
    (44, 72, BW, BH, "5  Verification", "11 consistency checks; Octave reference, 5 cases", LG, "-"),
    (44, 52, BW, BH, "6  Port to a Python desktop application", "same calculation chain, graphical interface", LB, "-"),
    (44, 32, BW, BH, "7  Design study and sensitivity analysis", "caster, kingpin inclination, arm angle, pinion, speed", LO, "-"),
    (132, 72, 70, BH, "Comparison of the two", "every output, 104 to 106 quantities per case", LG, (0, (3, 1.6))),
    (132, 32, 70, BH, "Experimental validation", "not part of this study (future work)", "white", (0, (3, 1.6))),
]
arrows = [((44, y - BH / 2), (44, y - 20 + BH / 2), "-") for y in (152, 132, 112, 92, 72, 52)]
arrows += [((82, 72), (97, 72), (0, (3, 1.6))), ((82, 32), (97, 32), (0, (3, 1.6)))]
fig, ax = boxes(174, 162, items, arrows)
ax.add_patch(FancyArrowPatch((97, 72), (82, 72), arrowstyle="-|>,head_length=2.6,head_width=1.3", lw=0.9,
                             color="black", ls=(0, (3, 1.6)), mutation_scale=1))
for i, (fc, lab) in enumerate(((LB, "Model development"), (LG, "Verification"), (LO, "Application"))):
    x = 10 + i * 52
    ax.add_patch(FancyBboxPatch((x, 6), 8, 5, boxstyle="round,pad=0,rounding_size=1", lw=0.9, ec="black", fc=fc))
    ax.text(x + 11, 8.5, lab, va="center", fontsize=9)
save(fig, 1)

# ---------------------------------------------------------------- Fig 2 calculation chain
BW2 = 82
X0, X1 = 47, 133
ys = [152, 132, 112, 92, 72, 52, 32]
main = [("Inputs", "vehicle, linkage, kingpin axis, tyre, manoeuvre"),
        ("Trapezoid kinematics", "loop closure, both turn directions"),
        ("Vehicle simulation", "two-track model, Magic Formula 5.2, Dormand–Prince"),
        ("Moments about the kingpin axes", "three-dimensional formulation"),
        ("Tie-rod and rack forces", "moment equilibrium of each steering arm"),
        ("Steering-wheel torque", "pinion radius and efficiency"),
        ("Design checks", "effort, turning radius, tie rod, steering column")]
items = [(X0, y, BW2, BH, a, b, "white", "-") for (a, b), y in zip(main, ys)]
side = [(132, "Ackermann study", "steering-arm angle optimisation"),
        (92, "Planar projection method", "cross-check, right turns only"),
        (52, "Both-direction check", "sine steer through the same chain")]
items += [(X1, y, 72, BH, a, b, "white", (0, (3, 1.6))) for y, a, b in side]
arrows = [((X0, y - BH / 2), (X0, y - 20 + BH / 2), "-") for y in ys[:-1]]
arrows += [((X0 + BW2 / 2, y), (X1 - 36, y), (0, (3, 1.6))) for y, _, _ in side]
fig, ax = boxes(174, 162, items, arrows)
ax.plot([10, 20], [12, 12], color="black", lw=0.9)
ax.text(23, 12, "Main calculation", va="center", fontsize=9)
ax.plot([70, 80], [12, 12], color="black", lw=0.9, ls=(0, (3, 1.6)))
ax.text(83, 12, "Side calculation", va="center", fontsize=9)
save(fig, 2)

# ---------------------------------------------------------------- Fig 3 app screenshots
a = Image.open("screenshots/inputs_page.png").convert("RGB")
b = Image.open("screenshots/plots_page.png").convert("RGB")
fig, axs = plt.subplots(2, 1, figsize=(174 * MM, 196 * MM), layout="constrained")
for axx, im, lab in zip(axs, (a, b), ("a", "b")):
    axx.imshow(np.asarray(im), interpolation="lanczos")
    axx.set_axis_off()
    axx.set_title(lab, loc="left", fontsize=12, fontweight="bold", pad=3)
save(fig, 3)

# ---------------------------------------------------------------- Fig 4 inner vs outer
o, i_, ia = map(np.array, (D["outer"], D["inner"], D["innerAck"]))
fig, ax = ax_new()
ev = max(1, len(o) // 8)
line(ax, o, i_, BLUE, "-", "o", "Linkage", every=ev)
line(ax, o, ia, VERM, (0, (6, 2)), "s", "Ideal Ackermann", every=(ev // 2, ev))
line(ax, o, o, GREEN, (0, (1.5, 1.5)), "^", "Parallel steer", every=ev)
ax.set_xlim(0, 25)
ax.set_ylim(0, 35)
ax.set_xlabel("Outer road-wheel angle (°)")
ax.set_ylabel("Inner road-wheel angle (°)")
ax.legend(loc="upper left")
save(fig, 4)

# ---------------------------------------------------------------- Fig 5 steering-wheel torque
fig, ax = ax_new()
ax.plot(t, D["Tsw"], color=BLUE, lw=1.8, label="Steering-wheel torque")
for y in (20, -20):
    ax.axhline(y, color=VERM, lw=1.2, ls=(0, (2, 2)), label="±20 N·m limit" if y > 0 else None)
ax.axhline(0, color="#777777", lw=0.6)
ax.set_xlim(0, 3)
ax.set_ylim(-25, 25)
ax.set_xlabel("Time (s)")
ax.set_ylabel("Steering-wheel torque (N·m)")
ax.legend(loc="upper right", ncols=2)
save(fig, 5)

# ---------------------------------------------------------------- Fig 6 contributions (left wheel)
ML = np.array(D["ML"])
fig, ax = ax_new(120 * MM)
ev = 40
line(ax, t, ML[:, 0], K, "-", None, "Total", lw=2.2)
line(ax, t, ML[:, 3], BLUE, (0, (1.5, 1.5)), "o", "Lateral force", every=(0, ev))
line(ax, t, ML[:, 4], VERM, (0, (6, 2, 1.5, 2)), "s", "Tyre self-aligning torque", every=(10, ev))
line(ax, t, ML[:, 1], GREEN, (0, (6, 2, 1.5, 2, 1.5, 2)), "^", "Vertical force", every=(20, ev))
line(ax, t, ML[:, 2], ORANGE, (0, (6, 2)), "D", "Longitudinal force", every=(30, ev))
ax.set_xlim(0, 3)
ax.set_ylim(-10, 100)
ax.set_xlabel("Time (s)")
ax.set_ylabel("Moment about steering axis (N·m)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=2)
save(fig, 6)

# ---------------------------------------------------------------- Fig 7 3-D vs planar
m = np.array(D["mask"]) > 0
pL = np.where(m, np.array(D["pL"]), np.nan)
pR = np.where(m, np.array(D["pR"]), np.nan)
fig, ax = ax_new(120 * MM)
line(ax, t, ML[:, 0], BLUE, "-", "o", "Left wheel, 3-D model", every=(0, 40))
line(ax, t, pL, BLUE, (0, (5, 2)), "o", "Left wheel, planar method", lw=1.4, every=(20, 40))
ax.lines[-1].set_markerfacecolor(BLUE)
line(ax, t, D["MR"], VERM, "-", "s", "Right wheel, 3-D model", every=(0, 40))
line(ax, t, pR, VERM, (0, (5, 2)), "s", "Right wheel, planar method", lw=1.4, every=(20, 40))
ax.lines[-1].set_markerfacecolor(VERM)
ax.set_xlim(0, 3)
ax.set_ylim(-10, 100)
ax.set_xlabel("Time (s)")
ax.set_ylabel("Moment about vertical axis (N·m)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=2)
save(fig, 7)

# ---------------------------------------------------------------- Fig 8 caster and KPI
fig, ax = ax_new()
cx, kx = S["caster_x"], S["kpi_x"]
ax.plot(cx, [o_["tsw"] for o_ in S["caster"]], color=BLUE, lw=1.6, marker="o", ms=6, label="Caster")
ax.plot(kx, [o_["tsw"] for o_ in S["kpi"]], color=VERM, lw=1.6, ls=(0, (5, 2)), marker="s", ms=6, mfc="white",
        mec=VERM, mew=1.2, label="Kingpin inclination")
ax.axhline(20, color="#555555", lw=1.0, ls=(0, (2, 2)))
ax.text(10.4, 20.3, "Limit", ha="right", va="bottom", fontsize=10, color="#555555")
ax.set_xlim(0, 12)
ax.set_ylim(0, 22)
ax.set_xticks(range(0, 13, 2))
ax.set_xlabel("Angle (°)")
ax.set_ylabel("Peak steering-wheel torque (N·m)")
ax.legend(loc="lower right")
save(fig, 8)
