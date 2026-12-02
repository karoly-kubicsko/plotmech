"""Energy bookkeeping: unit conversion and referencing."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import UNIT_TO_KCAL, ProfileError


@dataclass
class Point:
    """A stationary point after unit conversion and referencing."""

    pathway: int
    index: int
    name: str
    x: float
    G: float                       # relative free energy in the plot unit
    ts: bool = False
    spec: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> tuple[int, int]:
        return (self.pathway, self.index)


def _raw_value(value: Any, where: str) -> float:
    """``G`` may be a number or a list of numbers (summed, e.g. separated fragments)."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, (list, tuple)) and value and all(isinstance(v, (int, float)) for v in value):
        return float(sum(value))
    raise ProfileError(f"{where}: G must be a number or a list of numbers, got {value!r}")


def compute_points(cfg: dict) -> list[list[Point]]:
    """Convert all energies of *cfg* to relative values in the plot unit."""
    e = cfg["energy"]
    factor = UNIT_TO_KCAL[e["input_unit"]] / UNIT_TO_KCAL[e["unit"]]

    raw: list[list[tuple[dict, float]]] = []
    for i, pw in enumerate(cfg["pathways"]):
        raw.append([(pt, _raw_value(pt["G"], f"pathway {i}, point '{pt['name']}'"))
                    for pt in pw["points"]])

    ref = 0.0
    if e["reference"] is not None:
        matches = [g for pts in raw for pt, g in pts if pt["name"] == e["reference"]]
        if not matches:
            raise ProfileError(f"energy.reference: no point named '{e['reference']}'")
        ref = matches[0]
    elif e["input_unit"] in ("hartree", "eh", "au"):
        raise ProfileError("absolute energies (hartree) require energy.reference")

    out: list[list[Point]] = []
    for i, pts in enumerate(raw):
        out.append([
            Point(pathway=i, index=j, name=str(pt["name"]), x=float(pt["x"]),
                  G=(g - ref) * factor, ts=bool(pt["ts"]), spec=pt)
            for j, (pt, g) in enumerate(pts)
        ])
    return out


def energy_table(cfg: dict) -> str:
    """Plain-text table of the relative energies (useful for checking input)."""
    pts = compute_points(cfg)
    unit = cfg["energy"]["unit"]
    lines = [f"{'pathway':<20} {'point':<16} {'x':>6} {'G / ' + unit:>14}  TS"]
    for i, pw in enumerate(pts):
        pname = cfg["pathways"][i]["name"] or f"#{i}"
        for p in pw:
            lines.append(f"{pname:<20} {p.name:<16} {p.x:>6.2f} {p.G:>14.2f}  {'yes' if p.ts else ''}")
    return "\n".join(lines)
