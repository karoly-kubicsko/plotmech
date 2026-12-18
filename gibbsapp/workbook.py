"""Workbook: several sheets, each with its own diagram settings and optional manual LaTeX.

Saved as .xlsx, .ods or .numbers: one sheet per diagram sheet, plus a sheet
``_gibbsapp`` holding the settings and any manually edited LaTeX as JSON
(column A).  In .xlsx and .ods that sheet is hidden.  Numbers has no hidden sheets, so
in .numbers it is a visible last sheet, written only when a sheet has
non-default settings or manual LaTeX.  The files open normally in Excel,
LibreOffice or Numbers.
Read: .xlsx, .xlsm, .ods, .numbers, .csv.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

META_SHEET = "_gibbsapp"
META_NOTE = "Gibbs Profile app settings (JSON in column A). Do not edit; delete this sheet to reset."
SAVE_FORMATS = (".xlsx", ".ods", ".numbers")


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
                meta = _read_meta(rows)
                continue
            raw.append((ws.title, rows))
    elif ext == ".ods":
        import pandas as pd
        for name, df in pd.read_excel(path, sheet_name=None, header=None, engine="odf").items():
            rows = df.astype(object).values.tolist()
            if str(name) == META_SHEET:
                meta = _read_meta(rows)
                continue
            raw.append((str(name), rows))
    elif ext == ".numbers":
        from numbers_parser import Document
        doc = Document(str(path))
        for sh in doc.sheets:
            if sh.name == META_SHEET:
                meta = _read_meta([list(r) for r in sh.tables[0].rows(values_only=True)])
                continue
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


def _read_meta(rows: list[list]) -> dict:
    try:
        return json.loads("".join(str(r[0]) for r in rows if r and r[0]))
    except (ValueError, TypeError):
        return {}


def _meta_chunks(book: Workbook, only_if_needed: bool) -> list[str]:
    meta = {sh.name[:31]: {"settings": sh.settings, "manual_tex": sh.manual_tex} for sh in book.sheets}
    if only_if_needed and not any(m["settings"] or m["manual_tex"] is not None for m in meta.values()):
        return []
    text = json.dumps(meta)
    return [text[i:i + 30000] for i in range(0, len(text), 30000)]   # Excel cell limit 32767


def _cell_value(r: int, c: int, v):
    """Values (odd columns below row 1) are stored as numbers; everything else as text."""
    if v is None or v == "":
        return None
    if r > 0 and c % 2 == 1 and isinstance(v, str):
        try:
            return float(v.strip().replace("\u2212", "-").replace(",", "."))
        except ValueError:
            return v
    return v


def save(book: Workbook, path: str | Path) -> Path:
    """Save as .xlsx, .ods or .numbers (by extension; anything else becomes .xlsx)."""
    path = Path(path)
    if path.suffix.lower() not in SAVE_FORMATS:
        path = path.with_suffix(".xlsx")
    if path.suffix.lower() == ".numbers":
        return _save_numbers(book, path)
    if path.suffix.lower() == ".ods":
        return _save_ods(book, path)
    return _save_xlsx(book, path)


def _save_xlsx(book: Workbook, path: Path) -> Path:
    import openpyxl
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sh in book.sheets:
        ws = wb.create_sheet(sh.name[:31])
        for r, row in enumerate(sh.grid):
            ws.append([_cell_value(r, c, v) for c, v in enumerate(row)])
    ws = wb.create_sheet(META_SHEET)
    for chunk in _meta_chunks(book, only_if_needed=False):
        ws.append([chunk])
    ws.sheet_state = "hidden"
    wb.save(path)
    return path


def _save_ods(book: Workbook, path: Path) -> Path:
    from odf import teletype
    from odf.opendocument import OpenDocumentSpreadsheet
    from odf.style import Style, TableProperties
    from odf.table import Table, TableCell, TableRow
    from odf.text import P

    doc = OpenDocumentSpreadsheet()
    hidden = Style(name="taHidden", family="table")
    hidden.addElement(TableProperties(display="false"))
    doc.automaticstyles.addElement(hidden)

    def add_table(name, rows, style=None):
        table = Table(name=name, stylename=style) if style else Table(name=name)
        for r, row in enumerate(rows):
            tr = TableRow()
            for c, v in enumerate(row):
                value = _cell_value(r, c, v)
                if value is None:
                    tr.addElement(TableCell())
                    continue
                if isinstance(value, (int, float)):
                    cell = TableCell(valuetype="float", value=value)
                    cell.addElement(P(text=f"{value:g}"))
                else:
                    cell = TableCell(valuetype="string")
                    p = P()
                    teletype.addTextToElement(p, str(value))   # keeps repeated spaces
                    cell.addElement(p)
                tr.addElement(cell)
            table.addElement(tr)
        doc.spreadsheet.addElement(table)

    for sh in book.sheets:
        add_table(sh.name, sh.grid)
    add_table(META_SHEET, [[chunk] for chunk in _meta_chunks(book, only_if_needed=False)] or [[None]],
              style=hidden)
    doc.save(str(path))
    return path


def _save_numbers(book: Workbook, path: Path) -> Path:
    from numbers_parser import Document
    doc = Document()
    for i, sh in enumerate(book.sheets):
        if i == 0:
            doc.sheets[0].name = sh.name
        else:
            doc.add_sheet(sh.name, "Table 1")
        table = doc.sheets[i].tables[0]
        for r, row in enumerate(sh.grid):
            for c, v in enumerate(row):
                value = _cell_value(r, c, v)
                if value is not None:
                    table.write(r, c, value)
    chunks = _meta_chunks(book, only_if_needed=True)
    if chunks:
        doc.add_sheet(META_SHEET, "Table 1")
        table = doc.sheets[-1].tables[0]
        table.write(0, 1, META_NOTE)
        for r, chunk in enumerate(chunks):
            table.write(r, 0, chunk)
    doc.save(str(path))
    return path
