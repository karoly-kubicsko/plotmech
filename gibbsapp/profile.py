"""Turn a sheet (grid of cells) into reaction paths.

Sheet layout (one column pair per reaction path)::

    row 1:  <colour> | <path name, optional> | <colour> | <path name> ...
    row 2:  RC_0     | 0.0                   | RC_1     | 0.0
    row 3:  TS1_0    | 0.9                   | TS1_1    | 2.1
    ...

Row k+1 holds reaction step k (all paths share the horizontal positions).
An empty value cell means the path has no point at that step.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .colors import parse_color


@dataclass
class Point:
    step: int
    label: str
    value: float


@dataclass
class Path:
    index: int
    name: str
    color: tuple[int, int, int]
    points: list[Point] = field(default_factory=list)


class SheetError(ValueError):
    pass


def _cell(grid, r, c):
    if r < len(grid) and c < len(grid[r]):
        v = grid[r][c]
        if v is None:
            return ""
        if isinstance(v, float) and v != v:
            return ""
        return v
    return ""


def _blank(v) -> bool:
    return str(v).strip() == ""


def _number(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("\u2212", "-").replace(",", ".")
    return float(s)


def paths_from_grid(grid: list[list]) -> list[Path]:
    """Parse a sheet grid into paths. Raises SheetError with a cell reference."""
    ncols = max((len(r) for r in grid), default=0)
    paths: list[Path] = []
    for c in range(0, ncols - 1, 2):
        color_cell, name_cell = _cell(grid, 0, c), _cell(grid, 0, c + 1)
        column_has_data = any(not _blank(_cell(grid, r, c + 1)) for r in range(1, len(grid)))
        if _blank(color_cell) and _blank(name_cell) and not column_has_data:
            continue
        try:
            color = parse_color(color_cell) if not _blank(color_cell) else (0, 0, 0)
        except ValueError as exc:
            raise SheetError(f"cell {_ref(0, c)}: {exc}") from None
        path = Path(index=len(paths), name=str(name_cell).strip(), color=color)
        for r in range(1, len(grid)):
            label, value = _cell(grid, r, c), _cell(grid, r, c + 1)
            if _blank(value):
                if not _blank(label):
                    raise SheetError(f"cell {_ref(r, c + 1)}: label '{label}' has no value")
                continue
            try:
                g = _number(value)
            except ValueError:
                raise SheetError(f"cell {_ref(r, c + 1)}: '{value}' is not a number") from None
            path.points.append(Point(step=r - 1, label=str(label).strip(), value=g))
        if path.points:
            paths.append(path)
    if not paths:
        raise SheetError("the sheet contains no reaction path (expected: colour | name in row 1, "
                         "label | value pairs below)")
    return paths


def _ref(r: int, c: int) -> str:
    name = ""
    c += 1
    while c:
        c, rem = divmod(c - 1, 26)
        name = chr(65 + rem) + name
    return f"{name}{r + 1}"


def example_grid() -> list[list]:
    """The data of plot2-cont2.tex."""
    blue = ["light_cyan", "path 2", "RC_2", 0.0, "TS1_2", 4.6, "I1_2", -15.3, "TS2_2", -7.8,
            "I2_2", -16.1, "TS3_2", -9.7, "I3_2", -10.6, "TS4_2", -3.8, "PC_2", -6.0]
    green = ["green", "path 1", "RC_1", 0.0, "TS1_1", 2.1, "I1_1", -17.6, "TS2_1", -12.0,
             "I2_1", -18.6, "TS3_1", -8.2, "I3_1", -12.1, "TS4_1", -7.1, "PC_1", -10.0]
    red = ["red", "path 0", "RC_0", 0.0, "TS1_0", 0.9, "I1_0", -24.0, "TS2_0", -17.1,
           "I2_0", -23.4, "TS3_0", 5.5, "I3_0", -12.7, "TS4_0", -11.3, "PC_0", -14.6]
    rows = []
    for k in range(len(red) // 2):
        rows.append([red[2 * k], red[2 * k + 1], green[2 * k], green[2 * k + 1],
                     blue[2 * k], blue[2 * k + 1]])
    return rows
