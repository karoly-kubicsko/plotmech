"""gibbsapp build: the PDF (or the .tex) of a workbook without the window.

    gibbsapp build data.xlsx                    -> data.pdf (first sheet)
    gibbsapp build data.ods --sheet Sheet2 -o fig.pdf --tex fig.tex
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .latex import LatexError, compile_pdf, tex_from_grid
from .profile import SheetError
from .workbook import load


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gibbsapp build", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--sheet", help="sheet name (default: first)")
    ap.add_argument("-o", "--output", help="PDF output (default: <input>.pdf or <input>_<sheet>.pdf)")
    ap.add_argument("--tex", help="also write the LaTeX source here")
    ap.add_argument("-b", "--arrow", action="append", default=[], metavar="SPEC",
                    help="ΔG‡/ΔG arrow: 'auto', 'auto <path>', 'INT1 - TS2', '<path>: A - B' "
                         "(optional last word left/right); repeatable, replaces the saved ones")
    ap.add_argument("--all", action="store_true", help="build every sheet")
    args = ap.parse_args(argv)
    try:
        book = load(args.input)
        sheets = book.sheets if args.all else [
            next((s for s in book.sheets if s.name == args.sheet), None) if args.sheet else book.sheets[0]]
        if sheets[0] is None:
            raise SheetError(f"no sheet named '{args.sheet}'")
        for sh in sheets:
            settings = dict(sh.settings)
            if args.arrow:
                settings["arrows"] = "\n".join(args.arrow)
            tex = sh.manual_tex or tex_from_grid(sh.grid, settings)
            stem = Path(args.input).with_suffix("")
            out = Path(args.output) if (args.output and not args.all) else (
                stem.with_name(f"{stem.name}_{sh.name}.pdf") if len(book.sheets) > 1 else stem.with_suffix(".pdf"))
            if args.tex and not args.all:
                Path(args.tex).write_text(tex, encoding="utf-8")
            compile_pdf(tex, out)
            print(f"wrote {out}")
        return 0
    except (SheetError, LatexError, ValueError, FileNotFoundError) as exc:
        print(f"gibbsapp build: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
