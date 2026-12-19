"""gibbsapp - Gibbs Profile from the command line.

    gibbsapp [file]                 open the Gibbs Profile window (optionally with a workbook)
    gibbsapp build file [options]   build PDF(s) without the window (no Qt needed)
    gibbsapp build --help           options of 'build'
"""
from __future__ import annotations

import sys


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if args and args[0] == "build":
        from .cli import main as build
        return build(args[1:])
    if args and args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    try:
        from .gui import main as gui
    except ImportError as exc:
        print("gibbsapp: the window needs PySide6 (pip install -e \".[app]\"): "
              f"{exc}\n          'gibbsapp build FILE' works without it.", file=sys.stderr)
        return 2
    return gui([sys.argv[0]] + args)


if __name__ == "__main__":
    sys.exit(main())
