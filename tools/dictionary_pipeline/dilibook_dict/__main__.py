"""Command line entry point: python -m dilibook_dict <command>."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from .ai_apply import ApplyResult, apply_ai, validate_file
from .build_db import build_database, gzip_copy
from .cefr import load_cefr
from .chunks import write_new_chunks
from .ids import entry_key
from .merge import merge_basic
from .models import Entry
from .report import write_report
from .select import Selection, select_headwords
from .sources import SOURCES, SourceRecord, download_all
from .tatoeba import load_pairs
from .wiktionary_en import iter_raw_entries
from .wiktionary_vi import load_vi_glosses
from .wordnet import load_relations

HERE = Path(__file__).resolve().parent.parent
FULL_LIMIT = 30_000


def _source(cache: Path, key: str) -> Path:
    path = cache / SOURCES[key].filename
    if not path.exists():
        raise SystemExit(f"missing {path}; run `python -m dilibook_dict download` first")
    return path


def _records(cache: Path) -> dict[str, SourceRecord]:
    index = cache / "sources.json"
    if not index.exists():
        raise SystemExit(f"missing {index}; run `python -m dilibook_dict download` first")
    return {k: SourceRecord(**v) for k, v in json.loads(index.read_text(encoding="utf-8")).items()}


def _prepare(cache: Path, limit: int) -> tuple[Selection, list[Entry]]:
    english = _source(cache, "wiktionary_en")
    cefr = load_cefr(_source(cache, "cefrj"), _source(cache, "octanove"))
    selection = select_headwords(
        lambda: iter_raw_entries(english), cefr, limit=limit, include_all_cefr=limit >= FULL_LIMIT
    )
    keys = {entry_key(e.headword, e.pos) for e in selection.entries}
    headwords = {e.headword for e in selection.entries}
    vi = load_vi_glosses(_source(cache, "wiktionary_vi"))
    relations = load_relations(_source(cache, "wordnet"), keys)
    pairs = load_pairs(_source(cache, "tatoeba_pairs"), selection.forms, headwords)
    return selection, merge_basic(selection, vi, cefr, relations, pairs)


def _download(args: argparse.Namespace) -> int:
    for key, record in download_all(args.cache).items():
        print(f"{key}: {record.file} ({record.bytes} bytes, sha256 {record.sha256[:12]})")
    return 0


def _build(args: argparse.Namespace) -> int:
    records = _records(args.cache)
    selection, merged = _prepare(args.cache, args.limit)
    applied = apply_ai(merged, args.work)
    dev = args.limit < FULL_LIMIT
    name = "dictionary-dev" if dev else "dictionary"
    db = build_database(applied.entries, selection.forms, records, args.out / f"{name}.sqlite", args.data_version)
    archive = gzip_copy(db, prefix=name)
    previous = None
    if args.previous:
        con = sqlite3.connect(args.previous)
        previous = {row[0] for row in con.execute("SELECT id FROM senses")}
        con.close()
    report_name = "report-dev" if dev else "report"
    report = write_report(applied.entries, applied, args.out, name=report_name, previous_ids=previous)
    print(f"{archive}: {report['headwords']} headwords, {report['entries']} entries, tiers {report['tiers']}, "
          f"senses with Vietnamese {report['senses_with_vi_pct']}%, rejected {len(applied.rejected)}")
    return 0


def _chunks(args: argparse.Namespace) -> int:
    selection, merged = _prepare(args.cache, args.limit)
    raw = {entry_key(e.headword, e.pos): e for e in selection.entries}
    written = write_new_chunks(merged, raw, args.work, size=args.size)
    print(f"wrote {len(written)} new chunk(s) to {args.work / 'chunks'}")
    return 0


def _validate(args: argparse.Namespace) -> int:
    failed = 0
    for path in args.files:
        errors = validate_file(Path(path), args.kind, args.chunk)
        for error in errors:
            print(f"{path}: {error}", file=sys.stderr)
        failed += bool(errors)
    return 1 if failed else 0


def _report(args: argparse.Namespace) -> int:
    _, merged = _prepare(args.cache, args.limit)
    applied: ApplyResult = apply_ai(merged, args.work)
    report = write_report(applied.entries, applied, args.out)
    print(json.dumps({k: v for k, v in report.items() if k != "sample"}, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parses the command line and runs the chosen command."""
    parser = argparse.ArgumentParser(prog="python -m dilibook_dict")
    parser.add_argument("--cache", type=Path, default=HERE / "cache", help="downloaded sources")
    parser.add_argument("--work", type=Path, default=HERE / "work", help="chunk and AI output files")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("download", help="download every source into the cache").set_defaults(run=_download)

    build = commands.add_parser("build", help="build the dictionary database, archive and report")
    build.add_argument("--limit", type=int, default=FULL_LIMIT, help="headwords; below 30000 is a dev build")
    build.add_argument("--data-version", default=f"{date.today():%Y%m%d}.1")
    build.add_argument("--out", type=Path, default=HERE / "out")
    build.add_argument("--previous", type=Path, help="previous release database, to count lost sense ids")
    build.set_defaults(run=_build)

    chunks = commands.add_parser("chunks", help="write chunk files for headwords not yet chunked")
    chunks.add_argument("--limit", type=int, default=FULL_LIMIT)
    chunks.add_argument("--size", type=int, default=50)
    chunks.set_defaults(run=_chunks)

    validate = commands.add_parser("validate", help="check AI output files against their schema")
    validate.add_argument("--kind", choices=["enriched", "reviewed"], required=True)
    validate.add_argument("--chunk", type=Path, help="input chunk, to check keys and source_ids")
    validate.add_argument("files", nargs="+")
    validate.set_defaults(run=_validate)

    report = commands.add_parser("report", help="write the coverage report")
    report.add_argument("--limit", type=int, default=FULL_LIMIT)
    report.add_argument("--out", type=Path, default=HERE / "out")
    report.set_defaults(run=_report)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
