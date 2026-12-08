"""Command line entry point: python -m dilibook_dict <command>."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .ai_apply import validate_file


def _validate(args: argparse.Namespace) -> int:
    failed = 0
    for path in args.files:
        errors = validate_file(Path(path), args.kind)
        for error in errors:
            print(f"{path}: {error}", file=sys.stderr)
        failed += bool(errors)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    """Parses the command line and runs the chosen command."""
    parser = argparse.ArgumentParser(prog="python -m dilibook_dict")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="check AI output files against their schema")
    validate.add_argument("--kind", choices=["enriched", "reviewed"], required=True)
    validate.add_argument("files", nargs="+")
    validate.set_defaults(run=_validate)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
