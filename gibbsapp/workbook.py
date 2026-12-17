"""Workbook: several sheets, each with its own diagram settings and optional manual LaTeX.

Saved as .xlsx: one worksheet per sheet plus a hidden worksheet ``_gibbsapp``
holding the settings and any manually edited LaTeX as JSON, so the file
still opens normally in Excel, LibreOffice or Numbers.
Read: .xlsx, .xlsm, .ods, .numbers, .csv.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

META_SHEET = "_gibbsapp"


@dataclass
class Sheet:
    name: str
    grid: list[list] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    manual_tex: str | None = None     # set when the user edited the LaTeX by hand


@dataclass
class Workbook:
    sheets: list[Sheet] = field(default_factory=list)

    def unique_name(self, base: str = "Sheet") -> str:
        names = {s.name for s in self.sheets}
        i = len(self.sheets) + 1
        while f"{base}{i}" in names:
            i += 1
        return f"{base}{i}"


def _trim(grid: list[list]) -> list[list]:
    def blank(v):
        return v is None or (isinstance(v, float) and v != v) or str(v).strip() == ""
    rows = [list(r) for r in grid]
    while rows and all(blank(v) for v in rows[-1]):
        rows.pop()
    width = max((max((i + 1 for i, v in enumerate(r) if not blank(v)), default=0) for r in rows), default=0)
    return [[None if blank(v) else v for v in (r + [None] * width)[:width]] for r in rows]


def load(path: str | Path) -> Workbook:
    path = Path(path)
    ext = path.suffix.lower()
    meta: dict = {}
    raw: list[tuple[str, list[list]]] = []
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        for ws in wb.worksheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            if ws.title == META_SHEET:
                try:
                    meta = json.loads("".join(str(r[0]) for r in rows if r and r[0]))
                except (ValueError, TypeError):
                    meta = {}
                continue
            raw.append((ws.title, rows))
    elif ext == ".ods":
        import pandas as pd
        for name, df in pd.read_excel(path, sheet_name=None, header=None, engine="odf").items():
            raw.append((str(name), df.astype(object).values.tolist()))
    elif ext == ".numbers":
        from numbers_parser import Document
        doc = Document(str(path))
        for sh in doc.sheets:
            for tb in sh.tables:
                name = sh.name if len(sh.tables) == 1 else f"{sh.name} - {tb.name}"
                raw.append((name, [list(r) for r in tb.rows(values_only=True)]))
    elif ext == ".csv":
        import csv
        with open(path, newline="", encoding="utf-8-sig") as fh:
            raw.append((path.stem, [list(r) for r in csv.reader(fh)]))
    else:
        raise ValueError(f"unsupported file type '{ext}'")
    sheets = []
    for name, grid in raw:
        m = meta.get(name, {})
        sheets.append(Sheet(name=name, grid=_trim(grid), settings=m.get("settings", {}),
                            manual_tex=m.get("manual_tex")))
    return Workbook(sheets=sheets)


def save(book: Workbook, path: str | Path) -> Path:
    import openpyxl
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        path = path.with_suffix(".xlsx")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    meta = {}
    for sh in book.sheets:
        ws = wb.create_sheet(sh.name[:31])
        for row in sh.grid:
            ws.append(list(row))
        meta[sh.name[:31]] = {"settings": sh.settings, "manual_tex": sh.manual_tex}
    ws = wb.create_sheet(META_SHEET)
    text = json.dumps(meta)
    for i in range(0, len(text), 30000):          # Excel cell limit 32767 chars
        ws.append([text[i:i + 30000]])
    ws.sheet_state = "hidden"
    wb.save(path)
    return path
