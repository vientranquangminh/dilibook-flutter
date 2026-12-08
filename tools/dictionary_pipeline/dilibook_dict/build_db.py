"""Writing of the read-only SQLite dictionary database."""

from __future__ import annotations

import gzip
import json
import shutil
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .models import Entry, Example
from .sources import SourceRecord

SCHEMA_VERSION = "1"
SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE entries(
  id INTEGER PRIMARY KEY, headword TEXT NOT NULL, pos TEXT NOT NULL, ipa_uk TEXT, ipa_us TEXT,
  cefr TEXT, freq_rank INTEGER NOT NULL, tier TEXT NOT NULL, meaning_vi TEXT);
CREATE TABLE senses(
  id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, ord INTEGER NOT NULL, guideword TEXT,
  definition_en TEXT NOT NULL, meaning_vi TEXT, cefr TEXT, reviewed INTEGER NOT NULL);
CREATE TABLE examples(
  id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, sense_id INTEGER, ord INTEGER NOT NULL,
  text_en TEXT NOT NULL, text_vi TEXT, source TEXT NOT NULL);
CREATE TABLE relations(entry_id INTEGER NOT NULL, sense_id INTEGER, kind TEXT NOT NULL, word TEXT NOT NULL);
CREATE TABLE forms(form TEXT NOT NULL, entry_id INTEGER NOT NULL);
CREATE VIRTUAL TABLE search USING fts5(
  headword, meaning_vi, tokenize='unicode61 remove_diacritics 2', prefix='2 3');
"""
INDEXES = """
CREATE INDEX idx_entries_headword ON entries(headword);
CREATE INDEX idx_forms_form ON forms(form);
CREATE INDEX idx_senses_entry ON senses(entry_id);
CREATE INDEX idx_examples_sense ON examples(sense_id);
CREATE INDEX idx_examples_entry ON examples(entry_id);
CREATE INDEX idx_relations_entry ON relations(entry_id);
"""


def _search_text(entry: Entry) -> str:
    parts = [entry.meaning_vi] + [s.meaning_vi for s in entry.senses]
    return " ; ".join(p for p in parts if p)


def _insert_examples(con: sqlite3.Connection, entry_id: int, sense_id: int | None, examples: list[Example]) -> None:
    con.executemany(
        "INSERT INTO examples(entry_id, sense_id, ord, text_en, text_vi, source) VALUES (?,?,?,?,?,?)",
        [(entry_id, sense_id, i, x.text_en, x.text_vi, x.source) for i, x in enumerate(examples, start=1)],
    )


def build_database(
    entries: list[Entry],
    forms: dict[str, list[str]],
    sources: dict[str, SourceRecord],
    out_path: Path,
    data_version: str,
) -> Path:
    """Writes the dictionary database deterministically and returns its path."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.unlink(missing_ok=True)
    ordered = sorted(entries, key=lambda e: (e.freq_rank, e.headword, e.pos))
    ids_by_headword: dict[str, list[int]] = {}
    for entry in ordered:
        ids_by_headword.setdefault(entry.headword, []).append(entry.id)

    con = sqlite3.connect(out_path)
    try:
        con.executescript(SCHEMA)
        meta = {
            "data_version": data_version,
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "schema_version": SCHEMA_VERSION,
            "sources": json.dumps({k: asdict(v) for k, v in sorted(sources.items())}, ensure_ascii=False, sort_keys=True),
        }
        con.executemany("INSERT INTO meta VALUES (?, ?)", sorted(meta.items()))
        for e in ordered:
            con.execute(
                "INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?)",
                (e.id, e.headword, e.pos, e.ipa_uk, e.ipa_us, e.cefr, e.freq_rank, e.tier, e.meaning_vi),
            )
            for s in sorted(e.senses, key=lambda s: s.ord):
                con.execute(
                    "INSERT INTO senses VALUES (?,?,?,?,?,?,?,?)",
                    (s.id, e.id, s.ord, s.guideword, s.definition_en, s.meaning_vi, s.cefr, int(s.reviewed)),
                )
                _insert_examples(con, e.id, s.id, s.examples)
            _insert_examples(con, e.id, None, e.tatoeba)
            con.executemany(
                "INSERT INTO relations VALUES (?, NULL, ?, ?)",
                [(e.id, "synonym", w) for w in e.synonyms] + [(e.id, "antonym", w) for w in e.antonyms],
            )
            con.execute("INSERT INTO search(rowid, headword, meaning_vi) VALUES (?,?,?)",
                        (e.id, e.headword, _search_text(e)))
        con.executemany(
            "INSERT INTO forms VALUES (?, ?)",
            [(form, entry_id) for form, lemmas in sorted(forms.items())
             for lemma in lemmas for entry_id in ids_by_headword.get(lemma, ())],
        )
        con.executescript(INDEXES)
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()
    return out_path


def gzip_copy(path: Path, prefix: str = "dictionary") -> Path:
    """Writes <prefix>-v<data_version>.sqlite.gz next to the database and returns its path."""
    con = sqlite3.connect(path)
    try:
        (version,) = con.execute("SELECT value FROM meta WHERE key='data_version'").fetchone()
    finally:
        con.close()
    target = path.with_name(f"{prefix}-v{version}.sqlite.gz")
    with path.open("rb") as src, target.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as out:
            shutil.copyfileobj(src, out)
    return target
