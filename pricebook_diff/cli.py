"""Compare two local CSV files, writing to stdout or a new file."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import InputError, compare, to_csv
from .reader import MAX_BYTES


def load(path: Path, encoding: str) -> str:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise InputError(f"{path.name} exceeds 2 MiB")
    try:
        return raw.decode(encoding)
    except UnicodeError as error:
        raise InputError(f"Check encoding of {path.name}. Try --encoding cp1251 for a legacy export") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pricebook-diff", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument(
        "--mode", choices=("full", "patch"), default="full", help="In patch mode, omitted items are preserved"
    )
    parser.add_argument("--format", choices=("csv", "json"), default="json")
    parser.add_argument("--encoding", choices=("utf-8-sig", "cp1251"), default="utf-8-sig")
    parser.add_argument("-o", "--output", type=Path, help="New file only, in an existing directory")
    parser.add_argument("--check", action="store_true", help="Return 1 if changes or unresolved rows need attention")
    args = parser.parse_args(argv)
    try:
        before, after = (load(path, args.encoding) for path in (args.before, args.after))
        report = compare(before, after, mode=args.mode)
        content = to_csv(report) if args.format == "csv" else json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                stream.write(content)
        else:
            sys.stdout.buffer.write(content.encode("utf-8"))
    except (InputError, OSError) as error:
        parser.exit(2, f"pricebook-diff: {error}\n")
    counts = report["summary"]
    if args.check and any(counts[key] for key in ("added", "removed", "changed", "review")):
        return 1
    return 0
