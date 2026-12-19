"""ΔG‡ / ΔG arrows for spreadsheet-based figures (Gibbs Profile and plotMech.py).

Pure Python (no matplotlib, no Qt), so both programs can use it.

Specification: one arrow per line (or separated by ``;``)::

    auto                 largest barrier of every path
    auto mechA           largest barrier of one path (name or 1-based number)
    TS1 - INT1           arrow between two points (labels as in the sheet;
                         the dash needs spaces around it)
    mechB: INT1 - TS2    the same, when the labels are not unique
    2: A -> B            path by number; '->' works as well as '-'
    ... right / left     optional last word: side of the arrow (default right)

The *largest barrier* of a path is max(G_j - G_i) over i < j, i.e. the
highest point reachable from a lower, earlier one.  The arrow text is
``ΔG‡`` when the upper ("to") point is a transition state (label marked
with ``*``, label starting with "TS", or a local maximum of the path),
otherwise ``ΔG`` (e.g. reaction free energy from R to P).
"""
from __future__ import annotations

import re
from dataclasses import dataclass


from .profile import SheetError


class ArrowError(SheetError):
    """Invalid arrow specification (shown like a sheet error in the app)."""


@dataclass
class ArrowPoint:
    label: str
    value: float
    step: int
    ts: bool = False


@dataclass
class Arrow:
    path: int            # 0-based path index
    i_from: int          # index into that path's point list
    i_to: int
    side: str = "right"
    barrier: bool = True  # ΔG‡ (True) or ΔG (False)


# '->' or a dash with spaces around it, so labels such as 'TS1-B' stay whole
_SEP = re.compile(r"\s*(?:->|→)\s*|\s+[-–—]\s+")


def _norm(label: str) -> str:
    return label.strip().rstrip("*").strip()


def is_transition_state(points: list[ArrowPoint], i: int) -> bool:
    p = points[i]
    if p.ts or _norm(p.label).upper().startswith("TS"):
        return True
    neigh = [points[j].value for j in (i - 1, i + 1) if 0 <= j < len(points)]
    return len(neigh) == 2 and all(p.value > v for v in neigh)


def largest_barrier(points: list[ArrowPoint]) -> tuple[int, int] | None:
    best = None
    for j in range(len(points)):
        for i in range(j):
            d = points[j].value - points[i].value
            if d > 1e-12 and (best is None or d > best[0] + 1e-12):
                best = (d, i, j)
    return None if best is None else (best[1], best[2])


def _find_path(token: str, names: list[str | None]) -> int:
    t = token.strip()
    for k, n in enumerate(names):
        if n is not None and str(n).strip() == t:
            return k
    if t.isdigit() and 1 <= int(t) <= len(names):
        return int(t) - 1
    raise ArrowError(f"no path named '{t}' (use a path name from row 1 or its number 1..{len(names)})")


def _find_point(label: str, paths: list[list[ArrowPoint]], only: int | None) -> tuple[int, int]:
    want = _norm(label)
    hits = [(k, i) for k, pts in enumerate(paths) if only is None or k == only
            for i, p in enumerate(pts) if _norm(p.label) == want]
    if not hits:
        raise ArrowError(f"no point labelled '{want}'")
    if len({k for k, _ in hits}) > 1:
        raise ArrowError(f"'{want}' occurs in several paths; write 'path: {want} - …'")
    return hits[0]


def parse_arrows(spec: str | list[str] | None, paths: list[list[ArrowPoint]],
                 names: list[str | None]) -> list[Arrow]:
    """Resolve an arrow specification against the paths of a sheet."""
    if not spec:
        return []
    lines = spec if isinstance(spec, list) else re.split(r"[;\n]", spec)
    out: list[Arrow] = []
    for raw in lines:
        line = str(raw).split("#", 1)[0].strip()
        if not line:
            continue
        try:
            side = "right"
            m = re.search(r"\s+(left|right)$", line, re.I)
            if m:
                side, line = m.group(1).lower(), line[:m.start()].strip()
            if line.lower().split()[0] == "auto":
                rest = line[4:].strip()
                targets = [_find_path(rest, names)] if rest else range(len(paths))
                for k in targets:
                    ij = largest_barrier(paths[k])
                    if ij:
                        out.append(Arrow(k, ij[0], ij[1], side, True))
                continue
            only = None
            if ":" in line:
                head, line = line.split(":", 1)
                only = _find_path(head, names)
            parts = [p for p in _SEP.split(line.strip(), maxsplit=1) if p]
            if len(parts) != 2:
                raise ArrowError("expected 'FROM - TO'")
            k1, i1 = _find_point(parts[0], paths, only)
            k2, i2 = _find_point(parts[1], paths, k1 if only is None else only)
            if k1 != k2:
                raise ArrowError("both points must be on the same path")
            if i1 == i2:
                raise ArrowError("the two points are the same")
            out.append(Arrow(k1, i1, i2, side, is_transition_state(paths[k1], i2)
                             and paths[k1][i2].value >= paths[k1][i1].value))
        except ArrowError as exc:
            raise ArrowError(f"ΔG arrow '{str(raw).strip()}': {exc}") from None
    return out
