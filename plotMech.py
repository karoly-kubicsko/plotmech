#! /usr/bin/env python3
"""plotMech: free-energy profile from a spreadsheet, no post-editing needed.

Usage:
    python3 plotMech.py file.ods            # also .xlsx, .xls, .numbers, .csv
    python3 plotMech.py file.xlsx -o fig.pdf fig.png
    python3 plotMech.py file.numbers --style mystyle.yaml -s style.connector=smooth
    python3 plotMech.py file.ods --watch     # re-render on every save

Spreadsheet layout (as before):
    red | mechA | blue | mechB | green | mechC
    A   |  0.0  |  E   |  5.0  |  I    |  3.4
    ...
Colours may be the classic names (red, blue, Nblue, green, yellow, black,
gray1..gray5) or any matplotlib colour/hex code. Append '*' to a label to mark
a transition state.

Labels and values are placed automatically (no overlap with bars or with each
other). Single labels can be adjusted in an optional YAML style file, e.g.

    pathways_overrides:
      mechA:
        B: {name_position: below, offset: {energy: [0, -3]}}

ΔG‡ arrows (vertical double arrow with the value):
    python3 plotMech.py file.ods -b auto          # largest barrier of every path
    python3 plotMech.py file.ods -b "INT1 - TS2" -b "mechB: A - P left"
or in the style file:  barriers: [auto, "mechA: B - C"]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import yaml  # noqa: E402

from plotmech import ProfilePlot  # noqa: E402
from plotmech.config import ProfileError, apply_overrides, deep_merge, normalise  # noqa: E402
from plotmech.spreadsheet import read_spreadsheet  # noqa: E402
from plotmech.render import NAMED_COLORS  # noqa: E402
from gibbsapp.arrows import ArrowError, ArrowPoint, parse_arrows  # noqa: E402
from gibbsapp.colors import parse_color  # noqa: E402

# Look of the original plotMech.py (10x5 in, LaTeX, thick round bars, dashed connectors)
CLASSIC_STYLE = {
    "figure": {"size": [10, 5], "usetex": "auto", "font_family": "Computer Modern", "font_size": 14},
    "axes": {"ylabel": r"$\Delta G\ /\ {\rm kcal\cdot mol^{-1}}$", "xlabel": None,
             "label_fontsize": 20, "tick_fontsize": 18, "zero_line": False},
    "style": {"bar_width": 0.4, "bar_linewidth": 5, "bar_capstyle": "round",
              "connector": "dashed", "connector_linewidth": 2,
              "label_fontsize": 14, "name_position": "above", "energy_position": "below",
              "energy_format": "{:.1f}", "energy_in_parentheses": True,
              "energy_color": "pathway", "name_color": "pathway",
              "label_pad": 4, "label_gap": 0.5},
    "legend": {"show": False},
}


def sheet_color(spec):
    """Colour cell -> matplotlib colour: classic names, matplotlib names, '#rrggbb',
    'R,G,B' and every Gibbs Profile colour name (e.g. light_cyan)."""
    if not spec or spec in NAMED_COLORS:
        return spec
    from matplotlib.colors import is_color_like
    if is_color_like(spec):
        return spec
    try:
        return "#%02x%02x%02x" % parse_color(spec)
    except ValueError:
        raise ProfileError(f"unknown colour '{spec}' (use a name, 'R,G,B' or #rrggbb)") from None


def barrier_annotations(pathways: list[dict], specs: list[str]) -> list[dict]:
    """ΔG‡/ΔG arrows ('auto', 'INT1 - TS2', 'mechB: A - C', ...) as plotmech annotations."""
    pts = [[ArrowPoint(str(p["name"]), p["G"], p["x"], p.get("ts", False)) for p in pw["points"]]
           for pw in pathways]
    try:
        arrows = parse_arrows(specs, pts, [pw["name"] for pw in pathways])
    except ArrowError as exc:
        raise ProfileError(str(exc)) from None
    return [{"type": "barrier", "pathway": a.path, "from": a.i_from, "to": a.i_to,
             "side": a.side, "symbol": "barrier" if a.barrier else "delta"} for a in arrows]


def build_profile(sheet: Path, style_file: Path | None, overrides: list[str],
                  barriers: list[str] | None = None) -> dict:
    raw = dict(CLASSIC_STYLE)
    user = {}
    raw["pathways"] = read_spreadsheet(sheet)
    for pw in raw["pathways"]:          # same colour names / R,G,B as Gibbs Profile
        pw["color"] = sheet_color(pw["color"])
    per_point = {}
    if style_file:
        with open(style_file, encoding="utf-8") as fh:
            user = yaml.safe_load(fh) or {}
        per_point = user.pop("pathways_overrides", {}) or {}
        raw = deep_merge(raw, user)
    for pw in raw["pathways"]:
        for pt in pw["points"]:
            extra = per_point.get(pw["name"], {}).get(pt["name"])
            if extra:
                pt.update(extra)
    arrows = list(barriers or [])
    if style_file and user.get("barriers"):
        b = raw.pop("barriers")
        arrows = ([b] if isinstance(b, str) else list(b)) + arrows
    raw.pop("barriers", None)
    raw["annotations"] = list(raw.get("annotations") or []) + barrier_annotations(raw["pathways"], arrows)
    raw = apply_overrides(raw, overrides)
    cfg = normalise(raw)
    cfg["_base_dir"] = str(sheet.resolve().parent)
    return cfg


def render_once(args) -> list[Path]:
    sheet = Path(args.input)
    outputs = [Path(o) for o in args.output] if args.output else [sheet.with_suffix(".pdf")]
    plot = ProfilePlot(build_profile(sheet, Path(args.style) if args.style else None, args.set,
                                     args.barrier))
    try:
        return plot.save(outputs)
    finally:
        plot.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help=".ods, .xlsx, .xls, .numbers or .csv file")
    ap.add_argument("-o", "--output", nargs="+", help="output file(s) (default: <input>.pdf)")
    ap.add_argument("--style", help="optional YAML file with style settings / per-label adjustments")
    ap.add_argument("-s", "--set", action="append", default=[], metavar="KEY=VALUE",
                    help="override one setting, e.g. style.connector=smooth")
    ap.add_argument("-b", "--barrier", action="append", default=[], metavar="SPEC",
                    help="ΔG‡/ΔG arrow: 'auto' (largest barrier of every path), 'auto mechA', "
                         "'INT1 - TS2', 'mechB: A - C', optional last word left/right; repeatable")
    ap.add_argument("--watch", action="store_true", help="re-render whenever the input/style changes")
    args = ap.parse_args(argv)

    try:
        if not args.watch:
            for w in render_once(args):
                print(f"wrote {w}")
            return 0
        files = [Path(args.input)] + ([Path(args.style)] if args.style else [])
        last = None
        print("watching (Ctrl+C to stop)")
        while True:
            stamp = tuple(f.stat().st_mtime for f in files if f.exists())
            if stamp != last:
                last = stamp
                try:
                    print("wrote", ", ".join(map(str, render_once(args))))
                except Exception as exc:
                    print(f"error: {exc}", file=sys.stderr)
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    except (ProfileError, FileNotFoundError) as exc:
        print(f"plotMech: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
