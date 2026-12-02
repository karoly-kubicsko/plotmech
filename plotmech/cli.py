"""Command-line interface: ``plotmech render|watch|table|template``."""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from . import energy_table, normalise, render  # noqa: E402
from .config import ProfileError, apply_overrides  # noqa: E402

TEMPLATE = Path(__file__).with_name("template.yaml")


def _outputs(args) -> list[Path]:
    if args.output:
        outs = [Path(o) for o in args.output]
    else:
        outs = [Path(args.profile).with_suffix(".pdf")]
    if args.formats:
        stem = outs[0].with_suffix("")
        outs = [stem.with_suffix("." + f.strip().lstrip(".")) for f in args.formats.split(",")]
    return outs


def cmd_render(args) -> int:
    written = render(args.profile, _outputs(args), overrides=args.set)
    for w in written:
        print(f"wrote {w}")
    return 0


def cmd_watch(args) -> int:
    path = Path(args.profile)
    watched = [path] + [Path(p) for p in args.also]
    last = None
    print(f"watching {', '.join(map(str, watched))} (Ctrl+C to stop)")
    try:
        while True:
            stamp = tuple(p.stat().st_mtime if p.exists() else 0 for p in watched)
            if stamp != last:
                last = stamp
                try:
                    written = render(path, _outputs(args), overrides=args.set)
                    print(f"[{datetime.now():%H:%M:%S}] wrote {', '.join(map(str, written))}")
                except Exception as exc:  # keep watching after an editing error
                    print(f"[{datetime.now():%H:%M:%S}] error: {exc}", file=sys.stderr)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0


def cmd_table(args) -> int:
    import yaml
    with open(args.profile, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    print(energy_table(normalise(apply_overrides(raw, args.set))))
    return 0


def cmd_template(args) -> int:
    text = TEMPLATE.read_text(encoding="utf-8")
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="plotmech", description="Gibbs free-energy profile plotter")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("profile", help="YAML profile description")
        sp.add_argument("-o", "--output", nargs="+", help="output file(s); format from extension")
        sp.add_argument("-f", "--formats", help="comma-separated formats, e.g. pdf,svg,png")
        sp.add_argument("-s", "--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override a profile value, e.g. style.connector=smooth (repeatable)")

    sp = sub.add_parser("render", help="render a profile")
    common(sp)
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("watch", help="re-render whenever the profile (or images) change")
    common(sp)
    sp.add_argument("--also", nargs="*", default=[], help="additional files to watch")
    sp.add_argument("--interval", type=float, default=0.5, help="polling interval in s")
    sp.set_defaults(func=cmd_watch)

    sp = sub.add_parser("table", help="print relative energies (input check)")
    sp.add_argument("profile")
    sp.add_argument("-s", "--set", action="append", default=[])
    sp.set_defaults(func=cmd_table)

    sp = sub.add_parser("template", help="write an annotated template profile")
    sp.add_argument("output", nargs="?")
    sp.set_defaults(func=cmd_template)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ProfileError, FileNotFoundError) as exc:
        print(f"plotmech: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
