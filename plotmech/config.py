"""Profile description: loading, defaults, validation and overrides.

A profile is described by a plain mapping (normally a YAML file).  Every
section is optional except ``pathways``; missing values are filled from
:data:`DEFAULTS`.
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

DEFAULTS: dict[str, Any] = {
    "figure": {
        "size": [7.0, 4.5],          # inches
        "dpi": 300,                  # raster outputs only
        "font_family": "Computer Modern",  # LaTeX default; any installed font if usetex is false
        "font_size": 10,
        "usetex": "auto",            # true: LaTeX typesetting; "auto": LaTeX if installed,
                                     # otherwise matplotlib's Computer Modern (mathtext "cm")
        "latex_preamble": r"\usepackage{amsmath}",
        "title": None,
        "transparent": False,
    },
    "axes": {
        "ylabel": None,              # None -> derived from the energy unit
        "label_fontsize": None,      # axis-label size (None: figure.font_size)
        "tick_fontsize": None,       # tick-label size (None: figure.font_size)
        "xlabel": "Reaction coordinate",
        "ylim": None,                # [min, max] or None (automatic)
        "yticks": None,              # list or None (automatic)
        "spines": ["left"],          # visible spines
        "xticks": False,             # show ticks at the stationary-point x values
        "zero_line": True,           # thin dotted line at G = 0
        "margin": 0.04,              # fractional extra space around content
    },
    "style": {
        "bar_width": 0.55,           # in x units (one step = 1)
        "bar_linewidth": 2.5,
        "bar_capstyle": "butt",      # butt | round
        "connector": "dashed",       # dashed | solid | dotted | smooth | none
        "connector_linewidth": 1.0,
        "curve": False,              # True: one smooth curve through the points, no bars
        "ts_marker": None,           # e.g. "‡" appended to TS names; None = no marker
        "energy_format": "{:.1f}",
        "energy_position": "above",  # above | below
        "name_position": "below",    # above | below
        "energy_in_parentheses": False,
        "label_fontsize": 9,
        "name_fontweight": "bold",
        "energy_color": "pathway",   # "pathway" or a colour
        "name_color": "black",       # "pathway" or a colour
        "label_pad": 2.5,            # points between bar and first label
        "label_gap": 0.5,            # points between stacked labels
        "avoid_overlaps": True,
    },
    "energy": {
        "input_unit": "kcal/mol",    # kcal/mol | kJ/mol | eV | hartree
        "unit": "kcal/mol",          # unit of the plotted axis
        "reference": None,           # name of the point defined as zero
    },
    "legend": {
        "show": None,                # None -> shown when >1 named pathway
        "loc": "best",
        "frameon": False,
        "fontsize": 9,
    },
    "pathways": [],
    "annotations": [],
}

PATHWAY_DEFAULTS: dict[str, Any] = {
    "name": None,
    "color": None,
    "linestyle": None,               # connector linestyle override
    "linewidth": None,               # bar linewidth override
    "show_energies": True,
    "show_names": True,
    "zorder": 2,
    "points": [],
}

POINT_KEYS = {
    "name", "G", "x", "ts", "label", "energy_label", "show_energy", "show_name",
    "name_position", "energy_position", "offset", "color", "connect", "image",
    "bar", "fontsize",
}

UNIT_TO_KCAL = {
    "kcal/mol": 1.0,
    "kj/mol": 1.0 / 4.184,
    "ev": 23.060547830619,
    "hartree": 627.5094740631,
    "eh": 627.5094740631,
    "au": 627.5094740631,
}

UNIT_LABEL = {
    "kcal/mol": r"kcal$\,\cdot\,$mol$^{-1}$",
    "kj/mol": r"kJ$\,\cdot\,$mol$^{-1}$",
    "ev": "eV",
}


class ProfileError(ValueError):
    """Raised for an invalid profile description."""


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into a copy of *base*."""
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load(path: str | Path) -> dict:
    """Read a YAML profile file and return the normalised configuration."""
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    cfg = normalise(raw)
    cfg["_base_dir"] = str(path.resolve().parent)
    return cfg


def normalise(raw: dict) -> dict:
    """Apply defaults and validate a raw profile mapping."""
    if not isinstance(raw, dict):
        raise ProfileError("profile must be a mapping")
    unknown = set(raw) - set(DEFAULTS) - {"_base_dir"}
    if unknown:
        raise ProfileError(f"unknown top-level section(s): {sorted(unknown)}")
    cfg = deep_merge(DEFAULTS, raw)
    if not cfg["pathways"]:
        raise ProfileError("profile contains no pathways")

    pathways = []
    for i, pw in enumerate(cfg["pathways"]):
        pw = deep_merge(PATHWAY_DEFAULTS, pw)
        if not pw["points"]:
            raise ProfileError(f"pathway {i} has no points")
        pts = []
        for j, pt in enumerate(pw["points"]):
            if not isinstance(pt, dict):
                raise ProfileError(f"pathway {i}, point {j}: expected a mapping")
            bad = set(pt) - POINT_KEYS
            if bad:
                raise ProfileError(f"pathway {i}, point {j}: unknown key(s) {sorted(bad)}")
            if "G" not in pt:
                raise ProfileError(f"pathway {i}, point {j}: missing 'G'")
            pt = dict(pt)
            pt.setdefault("name", "")
            pt.setdefault("x", j)
            pt.setdefault("ts", False)
            pts.append(pt)
        pw["points"] = pts
        pathways.append(pw)
    cfg["pathways"] = pathways

    for key in ("input_unit", "unit"):
        unit = str(cfg["energy"][key]).lower()
        if unit not in UNIT_TO_KCAL:
            raise ProfileError(f"energy.{key}: unsupported unit '{unit}'")
        cfg["energy"][key] = unit
    if cfg["energy"]["unit"] in ("hartree", "eh", "au"):
        raise ProfileError("energy.unit: plot in kcal/mol, kJ/mol or eV")
    return cfg


def _parse_scalar(text: str) -> Any:
    return yaml.safe_load(text)


def apply_overrides(raw: dict, assignments: list[str]) -> dict:
    """Apply ``dotted.path=value`` overrides (values parsed as YAML).

    List elements are addressed by index, e.g. ``pathways.1.color=red`` or
    ``pathways.0.points.3.offset.name=[0,-6]``.
    """
    raw = copy.deepcopy(raw)
    for assignment in assignments:
        if "=" not in assignment:
            raise ProfileError(f"override '{assignment}' must have the form key=value")
        path, value = assignment.split("=", 1)
        keys = path.strip().split(".")
        node: Any = raw
        for k in keys[:-1]:
            if isinstance(node, list):
                node = node[int(k)]
            else:
                node = node.setdefault(k, {})
        last = keys[-1]
        if isinstance(node, list):
            node[int(last)] = _parse_scalar(value)
        else:
            node[last] = _parse_scalar(value)
    return raw
