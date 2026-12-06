"""Scientific figure style (after Lindsay, How to Write and Illustrate a Scientific Paper).

  * curves labelled directly, no legend box
  * curves distinguished by line type (or colour), bolder than the axes
  * no grid lines, no frame; separated axes; tick marks pointing outward
  * 1-2-5 tick intervals; axes end on round numbers
  * axis labels parallel to the axis, "Quantity (unit)"
  * plot area 1:1 unless the user chooses otherwise
"""
from __future__ import annotations

from dataclasses import dataclass

import matplotlib as mpl
import numpy as np
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator

INK = "#000000"
GREY = "#7A7A7A"
LIGHT = "#B0B0B0"
COLOURS = ["#1F5FBF", "#D2551E", "#178A5A", "#B8860B", "#8E44AD"]


@dataclass
class PlotStyle:
    mode: str = "publication"        # 'publication' (black line types) or 'colour'
    aspect: float | None = 1.0       # height/width of the plot area; None = fill
    watermark: str = ""


def _font_family():
    names = {f.name for f in font_manager.fontManager.ttflist}
    for n in ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"):
        if n in names:
            return n
    return "DejaVu Sans"


_FAMILY = None


def apply_rc():
    global _FAMILY
    _FAMILY = _font_family()
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [_FAMILY, "DejaVu Sans"],
        "font.size": 10,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "axes.unicode_minus": True,
        "axes.linewidth": 0.8,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "axes.grid": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.autolimit_mode": "round_numbers",
        "axes.xmargin": 0,
        "axes.ymargin": 0.04,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.size": 4,
        "ytick.major.size": 4,
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "xtick.color": INK,
        "ytick.color": INK,
        "lines.linewidth": 1.6,
        "lines.solid_capstyle": "round",
        "legend.frameon": False,
        "mathtext.fontset": "custom" if _FAMILY in ("Arial", "Helvetica", "Liberation Sans") else "dejavusans",
        "mathtext.rm": _FAMILY,
        "mathtext.it": f"{_FAMILY}:italic",
        "mathtext.bf": f"{_FAMILY}:bold",
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
    })


apply_rc()

# black line types in order (book: open/filled symbols or line types, max ~4 curves)
LINE_TYPES = [("-", INK, 1.6), ((0, (5, 3)), INK, 1.6), ((0, (1, 2.2)), INK, 2.0),
              ((0, (6, 2, 1.5, 2)), INK, 1.6), ("-", GREY, 1.6)]


class Plot:
    """Helper that draws one figure in the book style."""

    def __init__(self, fig, style: PlotStyle):
        self.fig = fig
        self.style = style
        self.ax = fig.add_subplot(111)
        self.labelled = []          # (line, label)
        self.k = 0

    def line(self, x, y, label=None, idx=None, emphasis=False, name=None, label_at=None):
        i = self.k if idx is None else idx
        self.k += 1
        ls, col, lw = LINE_TYPES[i % len(LINE_TYPES)]
        if self.style.mode == "colour":
            col = COLOURS[i % len(COLOURS)]
            ls = "-" if i < len(COLOURS) else (0, (5, 3))
            lw = 1.6
        if emphasis:
            ls, col, lw = "-", INK, 2.0
        ln, = self.ax.plot(x, y, linestyle=ls, color=col, lw=lw, zorder=3)
        ln.set_gid(name or label or "")
        if label:
            self.labelled.append((ln, label))
            ln._label_at = label_at          # None (automatic), an x value, or "end"
        return ln

    def ref(self, y, label):
        ln = self.ax.axhline(y, color=GREY, lw=0.8, ls=(0, (2, 2)), zorder=1)
        ln.set_gid(label)
        self.ax.annotate(label, xy=(1, y), xycoords=("axes fraction", "data"), xytext=(0, 3),
                         textcoords="offset points", ha="right", va="bottom", fontsize=8.5, color=GREY)
        return ln

    # ------------------------------------------------------------------
    def finish(self, xlabel, ylabel, locate=True, equal=False):
        ax = self.ax
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        for s in ("left", "bottom"):
            ax.spines[s].set_position(("outward", 5))
        if locate:
            ax.xaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
            ax.yaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
        if equal:
            ax.set_aspect("equal", adjustable="box")
        elif self.style.aspect:
            ax.set_box_aspect(self.style.aspect)
        ax.autoscale_view()
        if len(self.labelled) >= 2:
            self._direct_labels()
        if self.style.watermark:
            self.fig.text(0.99, 0.995, self.style.watermark, ha="right", va="top", fontsize=7.5,
                          color="#9A9A9A", alpha=0.9)

    def _direct_labels(self):
        """Place each label beside its own curve, in the spot (above or below)
        with the largest clearance from all curves and earlier labels across
        the whole width of the label."""
        ax, fig = self.ax, self.fig
        try:
            fig.canvas.draw()
            r = fig.canvas.get_renderer()
            bb = ax.get_window_extent(r)
        except Exception:  # noqa: BLE001
            return
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        sx = bb.width / ((x1 - x0) or 1)          # px per data unit
        sy = bb.height / ((y1 - y0) or 1)
        curves = []
        for ln, lab in self.labelled:
            x = np.asarray(ln.get_xdata(), float)
            y = np.asarray(ln.get_ydata(), float)
            ok = np.isfinite(x) & np.isfinite(y)
            curves.append((x[ok], y[ok]))
        mono = all(c[0].size > 2 and np.all(np.diff(c[0]) >= 0) for c in curves)
        # curves that coincide over their whole common range are one visual band
        same = set()
        for a in range(len(curves)):
            for b in range(a + 1, len(curves)):
                xa_, ya_ = curves[a]
                xb_, yb_ = curves[b]
                if xa_.size < 2 or xb_.size < 2 or not mono:
                    continue
                lo_, hi_ = max(xa_.min(), xb_.min()), min(xa_.max(), xb_.max())
                if hi_ <= lo_:
                    continue
                g = np.linspace(lo_, hi_, 200)
                if np.max(np.abs(np.interp(g, xa_, ya_) - np.interp(g, xb_, yb_))) * sy < 6:
                    same.update({(a, b), (b, a)})
        fs = 9
        boxes = []                                # placed label boxes in px (xa, xb, ya, yb)
        gap, h = 3.0, fs * 1.35
        texts = []
        for i, (ln, lab) in enumerate(self.labelled):
            x, y = curves[i]
            if x.size == 0:
                continue
            w = 0.56 * fs * len(lab) + 4
            at = getattr(ln, "_label_at", None)
            if isinstance(at, tuple) and at[0] == "on":
                ox = float(at[1])
                oy = float(np.interp(ox, x, y))
                cx_, cy_ = (ox - x0) * sx, (oy - y0) * sy
                boxes.append((cx_ - w / 2, cx_ + w / 2, cy_ - h / 2, cy_ + h / 2))
                t = ax.annotate(lab, xy=(ox, oy), ha="center", va="center", fontsize=fs,
                                color=ln.get_color(), zorder=6,
                                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none"))
                continue
            if at == "end":
                ex, ey = x[-1], y[-1]
                ecx, ecy = (ex - x0) * sx + 4, (ey - y0) * sy
                boxes.append((ecx, ecx + w, ecy - h / 2, ecy + h / 2))
                t = ax.annotate(lab, xy=(ex, ey), xytext=(4, 0), textcoords="offset points", ha="left",
                                va="center", fontsize=fs, color=ln.get_color(), zorder=5, annotation_clip=False)
                texts.append((t, True))
                continue
            if not mono:
                px, py, side = x[-1], y[-1], gap
            else:
                lo, hi = max(np.min(x), x0), min(np.max(x), x1)
                half = w / 2 / sx
                if at is not None:
                    cands = [float(at)]
                elif hi - lo <= 2 * half:
                    cands = [0.5 * (lo + hi)]
                else:
                    cands = np.linspace(lo + half, hi - half, 60)
                best = (-1e9, None, None, gap)
                for c in cands:
                    span = np.linspace(c - half, c + half, 11)
                    base = np.interp(c, x, y)
                    base_px = (base - y0) * sy
                    own = (np.interp(span, x, y) - y0) * sy
                    for side in (1, -1):
                        # lift the label clear of its own curve under the label width
                        rise = float(np.max(side * (own - base_px)))
                        off = gap + max(rise, 0.0)
                        ya = base_px + side * off
                        yb = base_px + side * (off + h)
                        lo_b, hi_b = min(ya, yb), max(ya, yb)
                        clear = min(lo_b, bb.height - hi_b)        # stay inside the axes
                        for j, (xj, yj) in enumerate(curves):
                            if j == i or xj.size == 0:
                                continue
                            inside = (span >= xj.min()) & (span <= xj.max())
                            if not np.any(inside):
                                continue
                            yv = (np.interp(span[inside], xj, yj) - y0) * sy
                            if (i, j) in same:          # coincident curve: one band
                                continue
                            d = np.where(yv < lo_b, lo_b - yv,
                                         np.where(yv > hi_b, yv - hi_b, -np.minimum(yv - lo_b, hi_b - yv)))
                            clear = min(clear, float(np.min(d)))
                        cx = (c - x0) * sx
                        for (xa, xb, ba, bb_) in boxes:
                            if xa < cx + w / 2 and cx - w / 2 < xb:
                                if ba < hi_b and lo_b < bb_:
                                    clear = min(clear, -50)
                                else:
                                    clear = min(clear, max(ba - hi_b, lo_b - bb_))
                        # distinctness: other curves must not run right next to this one here
                        distinct = 99.0
                        for j, (xj, yj) in enumerate(curves):
                            if j == i or (i, j) in same or xj.size == 0 or c < xj.min() or c > xj.max():
                                continue
                            distinct = min(distinct, abs((np.interp(c, xj, yj) - y0) * sy - base_px))
                        score = (min(clear, 14) - 3 * abs((c - lo) / ((hi - lo) or 1) - 0.5) - 0.05 * off
                                 - 1.5 * max(0.0, 10.0 - distinct))
                        if score > best[0]:
                            best = (score, c, base, side * off)
                _, px, py, side = best
            off = side                              # signed offset in px
            cx = (px - x0) * sx
            by = (py - y0) * sy
            ya, yb = by + off, by + off + (h if off > 0 else -h)
            boxes.append((cx - w / 2, cx + w / 2, min(ya, yb), max(ya, yb)))
            pt = off * 72.0 / fig.dpi
            t = ax.annotate(lab, xy=(px, py), xytext=(0, pt), textcoords="offset points",
                            ha="center", va="bottom" if off > 0 else "top", fontsize=fs,
                            color=ln.get_color(), zorder=5)
            texts.append((t, off > 0))

    def _separate(self, texts):
        """Nudge labels apart vertically if they overlap."""
        fig = self.fig
        try:
            r = fig.canvas.get_renderer()
        except Exception:  # noqa: BLE001
            return
        for _ in range(12):
            moved = False
            boxes = [t.get_window_extent(r) for t, _ in texts]
            for a in range(len(texts)):
                for b in range(a + 1, len(texts)):
                    if boxes[a].overlaps(boxes[b]):
                        ta, tb = texts[a][0], texts[b][0]
                        upper, lower = (ta, tb) if boxes[a].y0 >= boxes[b].y0 else (tb, ta)
                        ux, uy = upper.get_position() if hasattr(upper, "get_position") else (0, 0)
                        upper.xyann = (upper.xyann[0], upper.xyann[1] + 4)
                        lower.xyann = (lower.xyann[0], lower.xyann[1] - 4)
                        moved = True
            if not moved:
                break


def fmt(v: float, nd: int = 1) -> str:
    """Number for captions: decimal point, true minus sign, space between thousands."""
    s = f"{v:,.{nd}f}".replace(",", " ")
    return s.replace("-", "−")
