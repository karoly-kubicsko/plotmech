"""Read the classic plotMech spreadsheet layout (.ods, .xlsx, .xls, .numbers, .csv).

Layout (one column pair per mechanism)::

    red | mechA | blue | mechB | green | mechC      <- header: colour, mechanism name
    A   |  0.0  |  E   |  5.0  |  I    |  3.4       <- label, relative G
    B   | 38.0  |  F   | 22.5  |  J    | 15.8
    ...

Rows that are empty for a mechanism are skipped, so mechanisms may have a
different number of points.  A label may carry an optional suffix ``*`` to mark
a transition state (e.g. ``TS1*``); the ``*`` is not displayed.
"""
from __future__ import annotations

from pathlib import Path

from .config import ProfileError


def _rows_numbers(path: Path) -> list[list]:
    try:
        from numbers_parser import Document
    except ImportError as exc:  # pragma: no cover
        raise ProfileError("reading .numbers files needs: pip install numbers-parser") from exc
    table = Document(str(path)).sheets[0].tables[0]
    return [list(r) for r in table.rows(values_only=True)]


def _rows_pandas(path: Path) -> list[list]:
    import pandas as pd
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, header=None)
    else:
        engine = "odf" if path.suffix.lower() == ".ods" else None
        try:
            df = pd.read_excel(path, header=None, engine=engine)
        except ImportError as exc:
            need = "odfpy" if engine == "odf" else "openpyxl"
            raise ProfileError(f"reading {path.suffix} files needs: pip install {need}") from exc
    return df.astype(object).where(df.notna(), None).values.tolist()


def read_rows(path: str | Path) -> list[list]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    if path.suffix.lower() == ".numbers":
        return _rows_numbers(path)
    if path.suffix.lower() in (".ods", ".xlsx", ".xlsm", ".xls", ".csv"):
        return _rows_pandas(path)
    raise ProfileError(f"unsupported spreadsheet type '{path.suffix}'")


def _empty(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, float) and v != v)


def pathways_from_rows(rows: list[list]) -> list[dict]:
    if not rows:
        raise ProfileError("spreadsheet is empty")
    header = rows[0]
    pathways = []
    for c in range(0, len(header) - 1, 2):
        color, name = header[c], header[c + 1]
        if _empty(color) and _empty(name):
            continue
        points = []
        for r, row in enumerate(rows[1:], start=2):
            label = row[c] if c < len(row) else None
            value = row[c + 1] if c + 1 < len(row) else None
            if _empty(label) and _empty(value):
                continue
            try:
                G = round(float(value), 10)
            except (TypeError, ValueError):
                raise ProfileError(f"row {r}, column {c + 2}: '{value}' is not a number") from None
            label = "" if _empty(label) else str(label).strip()
            ts = label.endswith("*")
            points.append({"name": label.rstrip("*"), "G": G, "x": r - 2, "ts": ts})
        pathways.append({"name": None if _empty(name) else str(name),
                         "color": None if _empty(color) else str(color).strip(),
                         "points": points})
    if not pathways:
        raise ProfileError("no mechanisms found in the header row")
    return pathways


def read_spreadsheet(path: str | Path) -> list[dict]:
    """Return the ``pathways`` list of a profile read from a spreadsheet."""
    return pathways_from_rows(read_rows(path))
