"""Command-line interface for FileePy.

Mirrors the useful subset of the ``filee`` command:
    fileepy convert <file> --to <format> [-o <output>]
    fileepy formats [--category CAT]
    fileepy routes <source> <target>
    fileepy check
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core.converter import Converter
from .core.pipeline import _all_converters, convert
from .core.registry import FormatCategory, registry
from .core.routing import RoutePlanner


def _cmd_convert(args: argparse.Namespace) -> int:
    job = convert(args.input, args.to, args.output,
                  source_format=args.from_format,
                  options={"quality": args.quality} if args.quality else None)
    if job.state.value == "completed":
        print("OK:", ", ".join(str(p) for p in job.outputs))
        return 0
    print(f"FAILED: {job.error}", file=sys.stderr)
    return 1


def _cmd_formats(args: argparse.Namespace) -> int:
    formats = registry.all()
    if args.category:
        cat = FormatCategory(args.category)
        formats = [f for f in formats if f.category == cat]
    for f in sorted(formats, key=lambda x: (x.category.value, x.id)):
        aliases = f",{','.join(f.aliases)}" if f.aliases else ""
        print(f"{f.id:<12} {f.category.value:<12} {f.name}{aliases}")
    print(f"\n{len(formats)} formats", file=sys.stderr)
    return 0


def _cmd_routes(args: argparse.Namespace) -> int:
    try:
        steps = RoutePlanner().plan(args.source, args.target)
    except Exception as exc:
        print(f"No route: {exc}", file=sys.stderr)
        return 1
    print(" -> ".join([args.source] + [s.target for s in steps]))
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    ok = True
    for conv in sorted(_all_converters(), key=lambda c: c.id):
        available, reason = conv.status()
        mark = "OK  " if available else "MISS"
        print(f"{mark} {conv.id:<28} {reason}")
        ok = ok and available
    return 0 if ok else 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fileepy", description="FileePy format converter")
    p.add_argument("--version", action="version", version=f"fileepy {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("convert", help="Convert a file to another format")
    c.add_argument("input")
    c.add_argument("--to", required=True, help="target format id, e.g. pdf")
    c.add_argument("-o", "--output")
    c.add_argument("--from", dest="from_format", help="override source format id")
    c.add_argument("--quality", type=int)
    c.set_defaults(func=_cmd_convert)

    f = sub.add_parser("formats", help="List known formats")
    f.add_argument("--category")
    f.set_defaults(func=_cmd_formats)

    r = sub.add_parser("routes", help="Show the converter route between two formats")
    r.add_argument("source")
    r.add_argument("target")
    r.set_defaults(func=_cmd_routes)

    k = sub.add_parser("check", help="Check converter dependencies")
    k.set_defaults(func=_cmd_check)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
