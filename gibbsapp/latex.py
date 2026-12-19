"""Generate the pgfplots/TikZ source of a Gibbs free-energy diagram and compile it.

The output follows the structure of the group's ``plot2-cont2.tex``: a
``standalone`` document, one ``\\addplot`` per level bar, dashed connectors,
dots at the bar ends and bold ``name value`` labels.  Positions are computed
here, so any number of steps and paths is supported.

Label placement (per step column):
  * every label is a single line ``name value`` centred on its bar, placed
    above or below the bar;
  * all above/below combinations are tried and the one with no collision
    (label/label or label/bar) and the fewest labels on their non-preferred
    side wins - the preferred side is *above* for local maxima (TS-like
    points) and *below* for local minima;
  * if no combination is collision-free the labels of that column are
    stacked below the lowest (or above the highest) bar in the order of the
    bars, as in the hand-made I3 column of plot2-cont2.
Levels with identical values at the same step (e.g. the common reference
state) are drawn as one bar in the "shared" colour with joined labels.
"""
from __future__ import annotations

import itertools
import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path as FsPath

from .profile import Path, paths_from_grid

PT_PER_CM = 28.4527559

DEFAULT_SETTINGS: dict = {
    "width_cm": 27.0,           # axis box width
    "height_cm": 17.0,          # axis box height
    "ymin": None,               # None = automatic
    "ymax": None,
    "ytick_step": None,         # None = automatic
    "font_pt": 11,              # document class size (10, 11, 12)
    "bar_fraction": 0.5,        # bar length / step distance
    "bar_width_pt": 3.0,
    "connector_width_pt": 2.0,
    "connector_style": "dashed",   # dashed | dotted | densely dashed | solid
    "end_dots": True,
    "decimals": 1,
    "label_color": "black",     # "black" or "path"
    "merge_shared": True,       # one bar for identical levels at the same step
    "shared_color": "black",
    "show_reference_value": False,  # value label for a merged level at step 0
    "legend": False,
    "arrows": "",               # ΔG‡ arrows, see gibbsapp.arrows (e.g. "auto" or "INT1 - TS2")
    "ylabel": r"$\Delta G \,/\, \big( \textnormal{kcal} \cdot \textnormal{mol}^{-1} \big)$",
}

STEP = 50.0          # x distance between steps (axis units, as in plot2-cont2.tex)


@dataclass
class Level:
    step: int
    value: float
    paths: list[int]
    labels: list[str]
    color: str                  # LaTeX colour name
    side: str = "above"
    y_text: float = 0.0         # centre of the label line (axis units)
    text: str = ""
    preferred: str = "above"


@dataclass
class Layout:
    levels: list[Level] = field(default_factory=list)
    ymin: float = 0.0
    ymax: float = 0.0
    nsteps: int = 0


# --------------------------------------------------------------------------- text
_SUB = re.compile(r"^(.*?)_\{?([^_{}]+)\}?$")
_SPECIAL = {"&": r"\&", "%": r"\%", "#": r"\#", "~": r"\textasciitilde{}", "^": r"\^{}"}


def format_label(label: str) -> str:
    """'TS1_2' -> \\textbf{TS1}$_{2}$ ; text containing '\\' or '$' is used verbatim."""
    if not label:
        return ""
    if "\\" in label or "$" in label:
        return label
    m = _SUB.match(label)
    base, sub = (m.group(1), m.group(2)) if m else (label, None)
    base = "".join(_SPECIAL.get(ch, ch) for ch in base)
    out = rf"\textbf{{{base}}}"
    if sub is not None:
        out += rf"$_{{{sub}}}$"
    return out


def format_value(v: float, decimals: int) -> str:
    return rf"$\mathbf{{{v:.{decimals}f}}}$".replace("-0.0}", "0.0}")


def _visible_len(tex: str) -> int:
    s = re.sub(r"\\[a-zA-Z]+", "", tex)
    s = re.sub(r"[{}$_^]", "", s)
    return len(s)


# --------------------------------------------------------------------------- layout
def _levels(paths: list[Path], st: dict) -> list[Level]:
    levels: list[Level] = []
    for p in paths:
        for pt in p.points:
            if st["merge_shared"]:
                for lv in levels:
                    if lv.step == pt.step and abs(lv.value - pt.value) < 1e-9:
                        lv.paths.append(p.index)
                        lv.labels.append(pt.label)
                        lv.color = "sharedcolor"
                        break
                else:
                    levels.append(Level(pt.step, pt.value, [p.index], [pt.label], f"path{p.index}"))
            else:
                levels.append(Level(pt.step, pt.value, [p.index], [pt.label], f"path{p.index}"))
    # preferred side from the shape of the path around the point
    for lv in levels:
        votes = 0.0
        for i in lv.paths:
            pts = {q.step: q.value for q in paths[i].points}
            neigh = [pts[s] for s in (lv.step - 1, lv.step + 1) if s in pts]
            if neigh:
                votes += 1 if lv.value >= sum(neigh) / len(neigh) else -1
        lv.preferred = "above" if votes >= 0 else "below"
    # label text
    for lv in levels:
        names = [format_label(l) for l in lv.labels if l]
        name = r"\,".join(names)
        show_value = not (len(lv.paths) > 1 and lv.step == 0 and not st["show_reference_value"])
        val = format_value(lv.value, st["decimals"]) if show_value else ""
        lv.text = (name + (r"\ " if name and val else "") + val).strip()
    return levels


def _place_column(col: list[Level], h: float, gap: float, bar_t: float):
    """Choose above/below for each level of one step column (axis units)."""
    col = sorted(col, key=lambda lv: -lv.value)
    labelled = [lv for lv in col if lv.text]

    def interval(lv, side):
        if side == "above":
            return (lv.value + gap, lv.value + gap + h)
        return (lv.value - gap - h, lv.value - gap)

    def ok(assign):
        ivs = [interval(lv, s) for lv, s in zip(labelled, assign)]
        for a, b in itertools.combinations(ivs, 2):
            if a[0] < b[1] and b[0] < a[1]:
                return False
        for (lo, hi), lv in zip(ivs, labelled):
            for other in col:
                if other is lv:
                    continue
                if lo < other.value + bar_t / 2 and other.value - bar_t / 2 < hi:
                    return False
        return True

    best = None
    if len(labelled) <= 10:
        for assign in itertools.product(("above", "below"), repeat=len(labelled)):
            if ok(assign):
                cost = sum(s != lv.preferred for lv, s in zip(labelled, assign))
                if best is None or cost < best[0]:
                    best = (cost, assign)
    if best is not None:
        for lv, s in zip(labelled, best[1]):
            lv.side = s
            lo, hi = interval(lv, s)
            lv.y_text = (lo + hi) / 2
        return
    # fallback: stack the labels (order of the bars) on the preferred side of the group
    below = sum(lv.preferred == "below" for lv in labelled) >= len(labelled) / 2
    if below:
        y = col[-1].value - gap - h / 2
        for lv in labelled:
            lv.side, lv.y_text = "below", y
            y -= h
    else:
        y = col[0].value + gap + h / 2 + h * (len(labelled) - 1)
        for lv in labelled:
            lv.side, lv.y_text = "above", y
            y -= h


def compute_layout(paths: list[Path], settings: dict | None = None) -> Layout:
    st = {**DEFAULT_SETTINGS, **(settings or {})}
    levels = _levels(paths, st)
    nsteps = max(lv.step for lv in levels) + 1
    values = [lv.value for lv in levels]
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    ymin = st["ymin"] if st["ymin"] is not None else lo - 0.08 * span
    ymax = st["ymax"] if st["ymax"] is not None else hi + 0.08 * span
    font_cm = st["font_pt"] / PT_PER_CM

    def place(lo_y, hi_y):
        per_cm = (hi_y - lo_y) / st["height_cm"]
        h = 1.55 * font_cm * per_cm
        gap = 0.10 * per_cm + st["bar_width_pt"] / PT_PER_CM / 2 * per_cm
        bar_t = st["bar_width_pt"] / PT_PER_CM * per_cm
        for s in range(nsteps):
            col = sorted((lv for lv in levels if lv.step == s), key=lambda lv: -lv.value)
            # independent clusters: bars further apart than two label slots cannot interact
            cluster = []
            for lv in col:
                if cluster and cluster[-1].value - lv.value >= 2 * (h + gap) + bar_t:
                    _place_column(cluster, h, gap, bar_t)
                    cluster = []
                cluster.append(lv)
            if cluster:
                _place_column(cluster, h, gap, bar_t)
        tops = [lv.y_text + h / 2 for lv in levels if lv.text] + values
        bots = [lv.y_text - h / 2 for lv in levels if lv.text] + values
        pad = 0.02 * (hi_y - lo_y)
        return (st["ymin"] if st["ymin"] is not None else min(bots) - pad,
                st["ymax"] if st["ymax"] is not None else max(tops) + pad)

    for _ in range(12):
        new_min, new_max = place(ymin, ymax)
        if abs(new_min - ymin) < 1e-3 and abs(new_max - ymax) < 1e-3:
            break
        ymin, ymax = new_min, new_max
    # final pass with the final scale; then only widen the range (labels keep their spacing)
    for _ in range(20):
        need_min, need_max = place(ymin, ymax)
        if need_min >= ymin - 1e-9 and need_max <= ymax + 1e-9:
            break
        span = ymax - ymin
        ymin = min(ymin, need_min) - 1e-3 * span
        ymax = max(ymax, need_max) + 1e-3 * span
    return Layout(levels=levels, ymin=ymin, ymax=ymax, nsteps=nsteps)


def _tick_step(span: float) -> float:
    for step in (0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100):
        if span / step <= 10:
            return step
    return 10 ** math.ceil(math.log10(span / 10))


def _num(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- tex
def generate_tex(paths: list[Path], settings: dict | None = None) -> str:
    st = {**DEFAULT_SETTINGS, **(settings or {})}
    lay = compute_layout(paths, st)
    bar = STEP * st["bar_fraction"]
    xmin = -0.2 * STEP
    xmax = (lay.nsteps - 1) * STEP + bar + 0.2 * STEP
    step_t = st["ytick_step"] or _tick_step(lay.ymax - lay.ymin)
    t0 = math.ceil(lay.ymin / step_t - 1e-9) * step_t
    ticks = []
    t = t0
    while t <= lay.ymax + 1e-9:
        ticks.append(_num(t))
        t += step_t
    label_color = {"black": "black"}.get(st["label_color"], None)
    arrow_tex, x_need = _arrows_tex(paths, lay, st, bar, xmin, xmax)
    xmax = max(xmax, x_need)

    def x0(step):
        return 1 + step * STEP

    out = []
    w = out.append
    w(r"\documentclass[" + str(st["font_pt"]) + r"pt]{standalone}")
    w(r"\usepackage[english]{babel}")
    w(r"\usepackage[utf8]{inputenc}")
    w(r"\usepackage{tikz}")
    w(r"\usepackage{pgfplots}")
    w(r"\pgfplotsset{compat=1.17}")
    w(r"\usetikzlibrary{calc}")
    w(r"\usepackage[version=4]{mhchem}")
    w(r"\usepackage{amsmath}")
    w(r"\usepackage{mathtools}")
    w("")
    w("% Generated by gibbsapp: " + f"{len(paths)} path(s), {lay.nsteps} step(s).")
    w("% Colours of the reaction paths (from row 1 of the sheet)")
    w(r"\definecolor{sharedcolor}{RGB}{" + ",".join(map(str, _shared_rgb(st))) + "}")
    for p in paths:
        w(r"\definecolor{path" + str(p.index) + r"}{RGB}{" + ",".join(map(str, p.color)) + "}"
          + (f"  % {p.name}" if p.name else ""))
    w("")
    w(r"\begin{document}")
    w(r"\begin{tikzpicture}")
    w(r"\begin{axis}[")
    w(f"    scale only axis, width={_num(st['width_cm'])}cm, height={_num(st['height_cm'])}cm,")
    w(f"    ylabel={{{st['ylabel']}}},")
    w(f"    xmin={_num(xmin)}, xmax={_num(xmax)},")
    w(f"    ymin={_num(lay.ymin)}, ymax={_num(lay.ymax)},")
    w(f"    ytick={{{', '.join(ticks)}}},")
    w(r"    xtick=\empty,")
    w(r"    axis x line=none,")
    w(r"    axis y line=left,")
    w(r"    tick align=outside,")
    w(r"    axis line style={-},")
    w(r"    tick label style={font=\normalsize},")
    w(r"    ylabel style={font=\LARGE},")
    w(r"    clip=false,")
    w(r"    legend style={at={(1,1.02)}, anchor=south east, font=\small, draw=none, legend columns=-1, /tikz/every even column/.append style={column sep=8pt}},")
    w(r"    legend cell align=left,")
    w(r"]")
    # connectors first (below the bars)
    w("")
    w("% Connectors (one per path)")
    for p in paths:
        coords = []
        for pt in p.points:
            coords.append(f"({_num(x0(pt.step))},{_num(pt.value)}) ({_num(x0(pt.step) + bar)},{_num(pt.value)})")
        opts = f"{st['connector_style']}, color=path{p.index}, line width={_num(st['connector_width_pt'])}pt"
        w(rf"\addplot[{opts}, forget plot] coordinates {{ {' '.join(coords)} }};")
    # bars, labels, dots per step
    for s in range(lay.nsteps):
        w("")
        w(f"% ---- step {s}")
        for lv in sorted((lv for lv in lay.levels if lv.step == s), key=lambda l: -l.value):
            a, b = x0(s), x0(s) + bar
            w(rf"\addplot[color={lv.color}, line width={_num(st['bar_width_pt'])}pt, forget plot] "
              rf"coordinates {{ ({_num(a)},{_num(lv.value)}) ({_num(b)},{_num(lv.value)}) }};")
            if st["end_dots"]:
                w(rf"\fill[{lv.color}] (axis cs:{_num(a)},{_num(lv.value)}) circle (1.3pt) "
                  rf"(axis cs:{_num(b)},{_num(lv.value)}) circle (1.3pt);")
            if lv.text:
                col = label_color or (lv.color if lv.color != "sharedcolor" else "black")
                w(rf"\node[text={col}] at (axis cs:{_num((a + b) / 2)},{_num(lv.y_text)}) "
                  rf"{{\normalsize {lv.text}}};")
    if arrow_tex:
        w("")
        w("% Delta G arrows")
        out.extend(arrow_tex)
    if st["legend"]:
        w("")
        w("% Legend")
        for p in paths:
            if p.name:
                w(rf"\addlegendimage{{color=path{p.index}, line width={_num(st['bar_width_pt'])}pt}}")
                w(rf"\addlegendentry{{{p.name}}}")
    w(r"\end{axis}")
    w(r"\end{tikzpicture}")
    w(r"\end{document}")
    return "\n".join(out) + "\n"


def _arrows_tex(paths, lay, st, bar, xmin, xmax):
    """TikZ lines for the ΔG‡/ΔG arrows and the x extent they need."""
    from .arrows import ArrowPoint, parse_arrows
    pts = [[ArrowPoint(q.label, q.value, q.step) for q in p.points] for p in paths]
    arrows = parse_arrows(st.get("arrows") or "", pts, [p.name or None for p in paths])
    if not arrows:
        return [], xmax
    font_cm = st["font_pt"] / PT_PER_CM
    per_x = (xmax - xmin) / st["width_cm"]
    per_y = (lay.ymax - lay.ymin) / st["height_cm"]
    h = 1.3 * font_cm * per_y
    bar_t = st["bar_width_pt"] / PT_PER_CM * per_y

    def x0(step):
        return 1 + step * STEP

    obstacles = [(x0(lv.step) - 1, x0(lv.step) + bar + 1, lv.value - bar_t, lv.value + bar_t)
                 for lv in lay.levels]
    for lv in lay.levels:
        if lv.text:
            half = 0.5 * _visible_len(lv.text) * 0.6 * font_cm * per_x
            c = x0(lv.step) + bar / 2
            obstacles.append((c - half, c + half, lv.y_text - h / 2, lv.y_text + h / 2))
    gap = 0.07 * STEP
    pad = 0.15 * font_cm * per_x
    # pass 1: arrow positions (arrows over the same energy range are set side by side,
    # leaving room for the text) and their guide lines
    placed, used = [], []
    for ar in arrows:
        p = paths[ar.path]
        a, b = p.points[ar.i_from], p.points[ar.i_to]
        lo, hi = sorted((a.value, b.value))
        right = ar.side == "right"
        d = b.value - a.value
        num = f"{d:.{st['decimals']}f}"
        if float(num) == 0:
            num = f"{0:.{st['decimals']}f}"
        sym = r"\Delta G^{\ddagger}" if ar.barrier else r"\Delta G"
        tw = (len(f"dG = {num}") * 0.55 + 0.4) * font_cm * per_x
        xa = x0(b.step) + bar + gap if right else x0(b.step) - gap
        moved = True
        while moved:
            moved = False
            for (u0, u1, ul, uh) in used:
                if lo < uh and ul < hi and u0 - 0.02 * STEP <= xa <= u1 + 0.02 * STEP:
                    xa = u1 + 0.12 * STEP if right else u0 - 0.12 * STEP
                    moved = True
        used.append((xa - tw - pad, xa, lo, hi) if not right else (xa, xa + pad + tw, lo, hi))
        guides = []
        for q in (a, b):
            if not (x0(q.step) <= xa <= x0(q.step) + bar):
                end = x0(q.step) + bar if xa > x0(q.step) + bar else x0(q.step)
                guides.append((end, xa, q.value))
                obstacles.append((min(end, xa), max(end, xa), q.value - bar_t, q.value + bar_t))
        obstacles.append((xa - 0.2 * pad, xa + 0.2 * pad, lo, hi))
        placed.append((ar, p, a, b, xa, right, rf"${sym} = {num}$", tw, guides))

    # pass 2: text of each arrow, slid along the arrow to a free spot
    out, x_need, texts = [], xmax, []
    for ar, p, a, b, xa, right, text, tw, guides in placed:
        def rect(y, east):
            xs = (xa + pad, xa + pad + tw) if east else (xa - pad - tw, xa - pad)
            return xs + (y - h / 2, y + h / 2)

        def free(r):
            return not any(r[0] < o1 and o0 < r[1] and r[2] < oh and ol < r[3]
                           for (o0, o1, ol, oh) in obstacles + texts)

        choice = None
        for east in ((True, False) if right else (False, True)):
            for f in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.12, 0.88):
                y = a.value + f * (b.value - a.value)
                if free(rect(y, east)):
                    choice = (y, east)
                    break
            if choice:
                break
        y, east = choice or ((a.value + b.value) / 2, right)
        r = rect(y, east)
        texts.append(r)
        x_need = max(x_need, r[1] + 0.02 * STEP)
        col = f"path{p.index}"
        for end, x1, g in guides:      # dotted guides from the bar ends to the arrow
            out.append(rf"\draw[{col}, densely dotted, line width=0.6pt] "
                       rf"(axis cs:{_num(end)},{_num(g)}) -- (axis cs:{_num(x1)},{_num(g)});")
        out.append(rf"\draw[{col}, <->, >=stealth, line width=0.8pt] "
                   rf"(axis cs:{_num(xa)},{_num(a.value)}) -- (axis cs:{_num(xa)},{_num(b.value)});")
        anchor, shift = ("west", "3pt") if east else ("east", "-3pt")
        out.append(rf"\node[{col}, anchor={anchor}, xshift={shift}, fill=white, inner sep=1pt] "
                   rf"at (axis cs:{_num(xa)},{_num(y)}) {{\normalsize {text}}};")
    return out, x_need


def _shared_rgb(st):
    from .colors import parse_color
    try:
        return parse_color(st["shared_color"])
    except ValueError:
        return (0, 0, 0)


def tex_from_grid(grid, settings=None) -> str:
    return generate_tex(paths_from_grid(grid), settings)


# --------------------------------------------------------------------------- compile
_EXTRA_TEX_DIRS = ["/Library/TeX/texbin", "/usr/texbin", "/opt/homebrew/bin", "/usr/local/bin"]


def find_pdflatex() -> str | None:
    """Locate pdflatex; GUI apps on macOS do not inherit the shell PATH."""
    found = shutil.which("pdflatex")
    if found:
        return found
    candidates = list(_EXTRA_TEX_DIRS)
    for base in ("/usr/local/texlive", os.path.expanduser("~/texlive")):
        if os.path.isdir(base):
            for year in sorted(os.listdir(base), reverse=True):
                bindir = os.path.join(base, year, "bin")
                if os.path.isdir(bindir):
                    candidates += [os.path.join(bindir, a) for a in os.listdir(bindir)]
    for d in candidates:
        exe = os.path.join(d, "pdflatex")
        if os.access(exe, os.X_OK):
            return exe
    return None


class LatexError(RuntimeError):
    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.log = log


def _log_excerpt(log: str) -> str:
    lines = log.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("!"):
            return "\n".join(lines[i:i + 8])
    return "\n".join(lines[-20:])


def compile_pdf(tex: str, output: str | os.PathLike, timeout: int = 120) -> FsPath:
    """Compile *tex* with pdflatex and write the PDF to *output*."""
    exe = find_pdflatex()
    if not exe:
        raise LatexError("pdflatex not found. Install TeX Live (Linux) or MacTeX (macOS).")
    output = FsPath(output)
    with tempfile.TemporaryDirectory(prefix="gibbsapp-") as tmp:
        src = FsPath(tmp) / "diagram.tex"
        src.write_text(tex, encoding="utf-8")
        env = dict(os.environ)
        env["PATH"] = os.path.dirname(exe) + os.pathsep + env.get("PATH", "")
        try:
            proc = subprocess.run([exe, "-interaction=nonstopmode", "-halt-on-error", "diagram.tex"],
                                  cwd=tmp, capture_output=True, text=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            raise LatexError("pdflatex timed out") from None
        log_file = FsPath(tmp) / "diagram.log"
        log = log_file.read_text(errors="replace") if log_file.exists() else proc.stdout
        pdf = FsPath(tmp) / "diagram.pdf"
        if proc.returncode != 0 or not pdf.exists():
            raise LatexError("LaTeX error:\n" + _log_excerpt(log), log)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdf, output)
    return output
