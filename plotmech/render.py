"""Matplotlib rendering of a Gibbs free-energy profile."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
from matplotlib.transforms import Bbox

from .config import UNIT_LABEL, ProfileError
from .energies import Point, compute_points
from .layout import Label, LabelLayout

# Named colours of the group's utility.Nice() palette (usable as `color: red` etc.)
NAMED_COLORS = {"black": "#000000", "blue": "#007399", "Nblue": "#193198", "red": "#cc0000",
                "yellow": "#ffbf00", "green": "#009933", "gray1": "#BDBDBD", "gray2": "#969696",
                "gray3": "#737373", "gray4": "#525252", "gray5": "#252525"}


_LATEX_OK = None


def latex_available() -> bool:
    """True if matplotlib can typeset text with the installed LaTeX (checked once)."""
    global _LATEX_OK
    if _LATEX_OK is None:
        import shutil
        _LATEX_OK = False
        if shutil.which("latex") and (shutil.which("dvipng") or shutil.which("gs")):
            try:
                from matplotlib.texmanager import TexManager
                with plt.rc_context({"text.usetex": True}):
                    TexManager.get_text_width_height_descent(r"$\Delta G$ (5.0)", 10)
                _LATEX_OK = True
            except Exception:
                pass
    return _LATEX_OK


# Okabe-Ito colour-blind-safe palette
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]
LINESTYLES = {"dashed": (0, (4, 2.5)), "dotted": (0, (1, 1.8)), "solid": "-"}


def _smoothstep(x0, y0, x1, y1, n=60):
    """Cubic connecting two levels with zero slope at both ends."""
    t = np.linspace(0.0, 1.0, n)
    s = t * t * (3.0 - 2.0 * t)
    return x0 + (x1 - x0) * t, y0 + (y1 - y0) * s


class ProfilePlot:
    """Build a free-energy profile figure from a normalised configuration."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.points = compute_points(cfg)
        self.base_dir = Path(cfg.get("_base_dir", "."))
        self.fig = None
        self.ax = None
        u = cfg["figure"]["usetex"]
        self.usetex = latex_available() if u == "auto" else bool(u)

    # ------------------------------------------------------------------ helpers
    @property
    def st(self):
        return self.cfg["style"]

    def _rc(self) -> dict:
        f = self.cfg["figure"]
        cm = f["font_family"] in ("Computer Modern", "cm", "CMU Serif")
        rc = {
            "font.family": "serif" if (cm or self.usetex) else "sans-serif",
            "font.serif": (["cmr10", "CMU Serif", "DejaVu Serif"] if cm else [f["font_family"], "DejaVu Serif"]),
            "font.sans-serif": [f["font_family"], "DejaVu Sans"],
            "font.size": f["font_size"],
            "mathtext.fontset": "cm" if cm else "dejavuserif",
            "axes.formatter.use_mathtext": True,
            "axes.unicode_minus": True,
            "axes.linewidth": 0.8,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "svg.fonttype": "none",      # keep text editable in SVG
            "pdf.fonttype": 42,          # embed TrueType: text stays editable/searchable
            "ps.fonttype": 42,
        }
        if self.usetex:
            rc["text.usetex"] = True
            rc["text.latex.preamble"] = f["latex_preamble"]
        return rc

    def _color(self, i: int) -> str:
        pw = self.cfg["pathways"][i]
        if pw["color"]:
            return NAMED_COLORS.get(pw["color"], pw["color"])
        if len(self.cfg["pathways"]) == 1:
            return "black"
        return PALETTE[i % len(PALETTE)]

    def _format_energy(self, value: float, parentheses: bool = True) -> str:
        txt = self.st["energy_format"].format(value)
        if self.usetex:
            txt = f"${txt}$"
        else:
            txt = txt.replace("-", "−")
        if self.st["energy_in_parentheses"] and parentheses:
            txt = f"({txt})"
        return txt

    def find_point(self, pathway, ref) -> Point:
        pts = self.points[int(pathway)]
        if isinstance(ref, int):
            return pts[ref]
        for p in pts:
            if p.name == str(ref):
                return p
        raise ProfileError(f"pathway {pathway}: no point named '{ref}'")

    def _is_duplicate(self, p: Point, seen: list[Point]) -> bool:
        return any(q.name == p.name and abs(q.x - p.x) < 1e-9 and abs(q.G - p.G) < 1e-6 for q in seen)

    # ------------------------------------------------------------------ drawing
    def draw(self):
        cfg, st = self.cfg, self.st
        with plt.rc_context(self._rc()):
            self.fig, self.ax = plt.subplots(figsize=cfg["figure"]["size"], layout="constrained")
            self._draw_pathways()
            self._draw_labels()
            self._draw_images()
            self._draw_annotations()
            self._style_axes()
            self._fit()
        return self.fig

    def _draw_pathways(self):
        st, ax = self.st, self.ax
        w = 0.0 if st["curve"] else st["bar_width"]
        self.bar_artists = []
        for i, (pw, pts) in enumerate(zip(self.cfg["pathways"], self.points)):
            color = self._color(i)
            lw_bar = pw["linewidth"] or st["bar_linewidth"]
            z = pw["zorder"]
            conn = (pw["linestyle"] or st["connector"]).lower()

            if st["curve"]:
                xs, ys = [pts[0].x], [pts[0].G]
                for a, b in zip(pts[:-1], pts[1:]):
                    sx, sy = _smoothstep(a.x, a.G, b.x, b.G)
                    xs.extend(sx[1:]); ys.extend(sy[1:])
                ax.plot(xs, ys, color=color, lw=lw_bar * 0.6, zorder=z, solid_capstyle="round")
                ax.plot([p.x for p in pts], [p.G for p in pts], "o", ms=3, color=color, zorder=z)
            else:
                for p in pts:
                    if p.spec.get("bar", True):
                        c = p.spec.get("color", color)
                        ax.plot([p.x - w / 2, p.x + w / 2], [p.G, p.G], color=c, lw=lw_bar,
                                solid_capstyle=st["bar_capstyle"], zorder=z + 1)
                if conn != "none":
                    for a, b in zip(pts[:-1], pts[1:]):
                        if a.spec.get("connect", True) is False:
                            continue
                        x0, x1 = a.x + w / 2, b.x - w / 2
                        if conn == "smooth":
                            sx, sy = _smoothstep(x0, a.G, x1, b.G)
                            ax.plot(sx, sy, color=color, lw=st["connector_linewidth"], zorder=z)
                        else:
                            ls = LINESTYLES.get(conn)
                            if ls is None:
                                raise ProfileError(f"unknown connector style '{conn}'")
                            ax.plot([x0, x1], [a.G, b.G], color=color, ls=ls,
                                    lw=st["connector_linewidth"], zorder=z)

    def _draw_labels(self):
        st, ax = self.st, self.ax
        self.layout = LabelLayout(ax, pad=st["label_pad"], gap=st["label_gap"])
        w = 0.0 if st["curve"] else st["bar_width"]
        lw_pt = st["bar_linewidth"]
        seen: list[Point] = []

        for i, (pw, pts) in enumerate(zip(self.cfg["pathways"], self.points)):
            color = self._color(i)
            for p in pts:
                # every bar is an obstacle for the labels of other points
                self.layout.add_obstacle(p.key, self._bar_bbox_fn(p.x, p.G, w, lw_pt))
                if self._is_duplicate(p, seen):
                    continue
                seen.append(p)
                spec = p.spec
                offsets = spec.get("offset", {}) or {}
                fs = spec.get("fontsize", st["label_fontsize"])
                entries = []
                if pw["show_energies"] and spec.get("show_energy", True):
                    txt = spec.get("energy_label") or self._format_energy(p.G)
                    ec = color if st["energy_color"] == "pathway" else st["energy_color"]
                    entries.append(("energy", txt, ec, "normal",
                                    spec.get("energy_position", st["energy_position"]),
                                    "energy_position" in spec))
                if pw["show_names"] and spec.get("show_name", True) and (spec.get("label") or p.name):
                    txt = spec.get("label") or p.name
                    if p.ts and st["ts_marker"]:
                        mark = st["ts_marker"]
                        if self.usetex and mark == "\u2021":
                            mark = r"$^{\ddagger}$"
                        txt = f"{txt}{mark}"
                    if self.usetex and st["name_fontweight"] == "bold":
                        txt = rf"\textbf{{{txt}}}"
                    nc = color if st["name_color"] == "pathway" else st["name_color"]
                    entries.append(("name", txt, nc, st["name_fontweight"],
                                    spec.get("name_position", st["name_position"]),
                                    "name_position" in spec))
                for kind, txt, c, weight, side, locked in entries:
                    if side not in ("above", "below"):
                        raise ProfileError(f"point '{p.name}': position must be 'above' or 'below'")
                    art = ax.annotate(txt, xy=(p.x, p.G), xytext=(0, 0), textcoords="offset points",
                                      ha="center", va="bottom", fontsize=fs, color=c,
                                      fontweight=weight, zorder=5, annotation_clip=False)
                    nudge = tuple(offsets.get(kind, (0, 0)))
                    self.layout.add_label(p.key, (p.x, p.G), side, Label(art, kind, nudge, locked))

    def _bar_bbox_fn(self, x, G, w, lw_pt):
        ax = self.ax

        def fn(renderer):
            (x0, y0), (x1, _) = ax.transData.transform([(x - w / 2, G), (x + w / 2, G)])
            half = max(lw_pt, 3.0) / 2.0 * self.fig.dpi / 72.0
            if w == 0:  # curve mode: protect the marker
                x0, x1 = x0 - 2 * half, x1 + 2 * half
            return Bbox([[x0, y0 - half], [x1, y0 + half]])
        return fn

    def _artist_bbox_fn(self, artist):
        return lambda renderer: artist.get_window_extent(renderer)

    def _image(self, spec, xy, default_offset=(0, 45)):
        path = self.base_dir / spec["file"]
        if not path.exists():
            raise ProfileError(f"image not found: {path}")
        img = plt.imread(str(path))
        box = OffsetImage(img, zoom=spec.get("zoom", 0.25))
        ab = AnnotationBbox(box, xy, xybox=tuple(spec.get("offset", default_offset)),
                            xycoords="data", boxcoords="offset points", frameon=False,
                            pad=0, zorder=1, annotation_clip=False)
        self.ax.add_artist(ab)
        return ab

    def _draw_images(self):
        self.image_artists = []
        for pts in self.points:
            for p in pts:
                spec = p.spec.get("image")
                if spec:
                    if isinstance(spec, str):
                        spec = {"file": spec}
                    ab = self._image(spec, (p.x, p.G))
                    self.image_artists.append(ab)
                    self.layout.add_obstacle(None, self._artist_bbox_fn(ab))

    def _draw_annotations(self):
        ax, st = self.ax, self.st
        w = 0.0 if st["curve"] else st["bar_width"]
        self.annotation_artists = []
        used = []  # (x_left, x_right, G_low, G_high) of drawn arrows incl. their text
        renderer = self.fig.canvas.get_renderer()
        for k, ann in enumerate(self.cfg["annotations"]):
            kind = ann.get("type")
            if kind in ("barrier", "delta"):
                pw = ann.get("pathway", 0)
                a = self.find_point(pw, ann["from"])
                b = self.find_point(pw, ann["to"])
                color = ann.get("color", self._color(int(pw)))
                side = ann.get("side", "right")
                xa = ann.get("x", b.x + (w / 2 + 0.12) * (1 if side == "right" else -1))
                lo_g, hi_g = sorted((a.G, b.G))
                if "x" not in ann:
                    sgn = 1 if side == "right" else -1
                    moved = True
                    while moved:
                        moved = False
                        for (x0_, x1_, l_, h_) in used:
                            if lo_g < h_ and l_ < hi_g and x0_ - 0.03 <= xa <= x1_ + 0.03:
                                xa = (x1_ + 0.08) if sgn > 0 else (x0_ - 0.08)
                                moved = True
                dG = b.G - a.G
                if ann.get("text", "auto") == "auto":
                    barrier = ann.get("symbol", "barrier" if b.ts else "delta") == "barrier"
                    sym = r"\Delta G^{\ddagger}" if barrier else r"\Delta G"
                    txt = f"${sym}$ = {self._format_energy(dG, parentheses=False)}"
                else:
                    txt = ann["text"]
                ax.annotate("", xy=(xa, b.G), xytext=(xa, a.G),
                            arrowprops=dict(arrowstyle="<|-|>", color=color, lw=0.9,
                                            shrinkA=0, shrinkB=0, mutation_scale=7), zorder=4)
                # guide lines from the levels to the arrow
                for p in (a, b):
                    if abs(p.x - xa) > w / 2:
                        x_edge = p.x + w / 2 * np.sign(xa - p.x)
                        ax.plot([x_edge, xa], [p.G, p.G], color=color, lw=0.6,
                                ls=LINESTYLES["dotted"], zorder=1)
                ha = "left" if side == "right" else "right"
                ox, oy = ann.get("offset", (0, 0))
                t = ax.annotate(txt, xy=(xa, (a.G + b.G) / 2), xytext=((4 if ha == "left" else -4) + ox, oy),
                                textcoords="offset points", ha=ha, va="center",
                                fontsize=ann.get("fontsize", st["label_fontsize"]), color=color,
                                zorder=5, annotation_clip=False,
                                bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))
                # slide the text along the arrow (then try the other side) until it
                # covers no bar and no earlier arrow
                inv = ax.transData.inverted()
                bars = [(q.x - w / 2 - 0.05, q.x + w / 2 + 0.05, q.G) for pts in self.points for q in pts]

                def clash(bb):
                    pad = 0.01 * (ax.get_ylim()[1] - ax.get_ylim()[0])
                    if any(x0_ < bb.x1 and bb.x0 < x1_ and bb.y0 - pad < g < bb.y1 + pad
                           for x0_, x1_, g in bars):
                        return True
                    return any(bb.x0 < x1_ and x0_ < bb.x1 and bb.y0 < h_ and l_ < bb.y1
                               for x0_, x1_, l_, h_ in used)

                if "offset" not in ann:
                    done = False
                    for flip in (False, True):
                        h_side = ha if not flip else ("right" if ha == "left" else "left")
                        t.set_ha(h_side)
                        t.xyann = ((4 if h_side == "left" else -4), 0)
                        for f in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.12, 0.88):
                            t.xy = (xa, a.G + f * (b.G - a.G))
                            if not clash(t.get_window_extent(renderer).transformed(inv)):
                                done = True
                                break
                        if done:
                            break
                    if not done:
                        t.set_ha(ha)
                        t.xyann = ((4 if ha == "left" else -4), 0)
                        t.xy = (xa, (a.G + b.G) / 2)
                self.annotation_artists.append(t)
                self.layout.add_obstacle(None, self._artist_bbox_fn(t))
                bb = t.get_window_extent(renderer).transformed(inv)
                used.append((min(xa, bb.x0), max(xa, bb.x1), lo_g, hi_g))
            elif kind == "text":
                t = ax.text(ann["x"], ann["y"], ann["text"], ha=ann.get("ha", "center"),
                            va=ann.get("va", "center"), rotation=ann.get("rotation", 0),
                            fontsize=ann.get("fontsize", st["label_fontsize"]),
                            color=ann.get("color", "black"), zorder=5,
                            bbox=ann.get("box") and dict(boxstyle="round,pad=0.3", fc="white",
                                                         ec=ann.get("color", "black"), lw=0.6))
                self.annotation_artists.append(t)
                self.layout.add_obstacle(None, self._artist_bbox_fn(t))
            elif kind == "arrow":
                ax.annotate(ann.get("text", ""), xy=tuple(ann["to"]), xytext=tuple(ann["from"]),
                            arrowprops=dict(arrowstyle=ann.get("style", "-|>"),
                                            color=ann.get("color", "black"), lw=0.9,
                                            connectionstyle=ann.get("connection", "arc3")),
                            fontsize=ann.get("fontsize", st["label_fontsize"]), zorder=4)
            elif kind == "image":
                ab = self._image(ann, (ann["x"], ann["y"]), default_offset=(0, 0))
                self.image_artists.append(ab)
                self.layout.add_obstacle(None, self._artist_bbox_fn(ab))
            elif kind == "hline":
                ax.axhline(ann["y"], color=ann.get("color", "0.5"), lw=ann.get("lw", 0.6),
                           ls=LINESTYLES.get(ann.get("style", "dotted"), ":"), zorder=0)
            else:
                raise ProfileError(f"annotation {k}: unknown type '{kind}'")

    def _style_axes(self):
        cfg, ax = self.cfg, self.ax
        a = cfg["axes"]
        unit = cfg["energy"]["unit"]
        ylabel = a["ylabel"]
        if ylabel is None:
            ylabel = rf"$\Delta G$ / {UNIT_LABEL[unit]}"
        ax.set_ylabel(ylabel, fontsize=a["label_fontsize"])
        if a["tick_fontsize"]:
            ax.tick_params(axis="both", which="major", labelsize=a["tick_fontsize"])
        if a["xlabel"]:
            ax.set_xlabel(a["xlabel"], fontsize=a["label_fontsize"])
        for name, spine in ax.spines.items():
            spine.set_visible(name in a["spines"])
        if not a["xticks"]:
            ax.set_xticks([])
        else:
            xs = sorted({p.x for pts in self.points for p in pts})
            ax.set_xticks(xs)
        if a["yticks"] is not None:
            ax.set_yticks(a["yticks"])
        if a["zero_line"]:
            ax.axhline(0.0, color="0.6", lw=0.5, ls=LINESTYLES["dotted"], zorder=0)
        if cfg["figure"]["title"]:
            ax.set_title(cfg["figure"]["title"])

        leg = cfg["legend"]
        named = [(i, pw) for i, pw in enumerate(cfg["pathways"]) if pw["name"]]
        show = leg["show"] if leg["show"] is not None else len(named) > 1
        if show and named:
            handles = [Line2D([], [], color=self._color(i), lw=self.st["bar_linewidth"], label=pw["name"])
                       for i, pw in named]
            ax.legend(handles=handles, loc=leg["loc"], frameon=leg["frameon"], fontsize=leg["fontsize"])
            legend = ax.get_legend()
            self.layout.add_obstacle(None, self._artist_bbox_fn(legend))

    # ------------------------------------------------------------------ limits
    def _fit(self):
        ax, a, st = self.ax, self.cfg["axes"], self.st
        xs = [p.x for pts in self.points for p in pts]
        Gs = [p.G for pts in self.points for p in pts]
        w = 0.0 if st["curve"] else st["bar_width"]
        ax.set_xlim(min(xs) - w / 2 - 0.15, max(xs) + w / 2 + 0.15)
        user_ylim = a["ylim"]
        if user_ylim:
            ax.set_ylim(*user_ylim)
        else:
            span = (max(Gs) - min(Gs)) or 1.0
            ax.set_ylim(min(Gs) - 0.02 * span, max(Gs) + 0.02 * span)

        for _ in range(4):
            self.fig.canvas.draw()
            renderer = self.fig.canvas.get_renderer()
            if st["avoid_overlaps"]:
                self.layout.solve(renderer)
            else:
                self.layout.reset()
                self.layout.place_all(renderer)
            boxes = self.layout.extents(renderer)
            boxes += [art.get_window_extent(renderer) for art in self.image_artists + self.annotation_artists]
            if not boxes:
                break
            u = Bbox.union(boxes)
            (dx0, dy0), (dx1, dy1) = ax.transData.inverted().transform([(u.x0, u.y0), (u.x1, u.y1)])
            x0, x1 = ax.get_xlim()
            y0, y1 = ax.get_ylim()
            m = a["margin"]
            nx0, nx1 = min(x0, dx0 - m * (x1 - x0)), max(x1, dx1 + m * (x1 - x0))
            ny0, ny1 = min(y0, dy0 - m * (y1 - y0)), max(y1, dy1 + m * (y1 - y0))
            changed = not np.allclose([x0, x1], [nx0, nx1])
            ax.set_xlim(nx0, nx1)
            if not user_ylim:
                changed |= not np.allclose([y0, y1], [ny0, ny1])
                ax.set_ylim(ny0, ny1)
            if not changed:
                break
        self.fig.canvas.draw()

    # ------------------------------------------------------------------ output
    def save(self, outputs: Iterable[str | Path]):
        if self.fig is None:
            self.draw()
        f = self.cfg["figure"]
        written = []
        with plt.rc_context(self._rc()):
            for out in outputs:
                out = Path(out)
                out.parent.mkdir(parents=True, exist_ok=True)
                self.fig.savefig(out, dpi=f["dpi"], transparent=f["transparent"])
                written.append(out)
        return written

    def close(self):
        if self.fig is not None:
            plt.close(self.fig)
