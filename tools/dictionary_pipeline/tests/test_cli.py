import gzip
import hashlib
import json
import shutil
import sqlite3
import zipfile
from dataclasses import asdict
from pathlib import Path

import pytest

from dilibook_dict import frequency
from dilibook_dict.__main__ import main
from dilibook_dict.sources import SOURCES, SourceRecord

FIXTURES = Path(__file__).parent / "fixtures"
RANKS = {"bank": 1, "run": 2, "child": 3, "may": 4, "set": 5, "children": 6, "went": 7}


def _gzip(src, dst):
    dst.write_bytes(gzip.compress(src.read_bytes(), mtime=0))


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(frequency, "_ranks", lambda: RANKS)
    cache = tmp_path / "cache"
    cache.mkdir()
    shutil.copy(FIXTURES / "en_sample.jsonl", cache / SOURCES["wiktionary_en"].filename)
    _gzip(FIXTURES / "vi_sample.jsonl", cache / SOURCES["wiktionary_vi"].filename)
    _gzip(FIXTURES / "oewn_sample.xml", cache / SOURCES["wordnet"].filename)
    shutil.copy(FIXTURES / "cefrj_sample.csv", cache / SOURCES["cefrj"].filename)
    shutil.copy(FIXTURES / "octanove_sample.csv", cache / SOURCES["octanove"].filename)
    with zipfile.ZipFile(cache / SOURCES["tatoeba_pairs"].filename, "w") as z:
        z.writestr("vie.txt", (FIXTURES / "tatoeba_sample.tsv").read_text(encoding="utf-8"))
    records = {}
    for key, spec in SOURCES.items():
        data = (cache / spec.filename).read_bytes()
        records[key] = asdict(SourceRecord(spec.name, spec.url, spec.filename, hashlib.sha256(data).hexdigest(),
                                           len(data), "2026-12-08T00:00:00+00:00", spec.licence, spec.attribution))
    (cache / "sources.json").write_text(json.dumps(records))
    return tmp_path


def _args(root, *extra):
    return ["--cache", str(root / "cache"), "--work", str(root / "work"), *extra]


def _tables(path):
    con = sqlite3.connect(path)
    rows = {t: con.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()
            for t in ("entries", "senses", "examples", "relations", "forms")}
    con.close()
    return rows


def test_build_end_to_end_on_fixtures(cache):
    out = cache / "out"
    args = ["build", "--limit", "3", "--data-version", "20261208.1", "--out", str(out)]
    assert main(_args(cache, *args)) == 0
    db = out / "dictionary-dev.sqlite"
    con = sqlite3.connect(db)
    headwords = sorted(r[0] for r in con.execute("SELECT DISTINCT headword FROM entries"))
    con.close()
    assert headwords == ["bank", "child", "run"]
    assert (out / "dictionary-dev-v20261208.1.sqlite.gz").exists()
    assert json.loads((out / "report-dev.json").read_text())["headwords"] == 3
    assert (out / "report-dev.html").exists()
    assert not (out / "report.json").exists()
    first = _tables(db)
    assert main(_args(cache, *args)) == 0
    assert _tables(db) == first


def test_full_build_names(cache):
    out = cache / "out"
    assert main(_args(cache, "build", "--data-version", "20261208.2", "--out", str(out))) == 0
    assert (out / "dictionary-v20261208.2.sqlite.gz").exists()
    assert json.loads((out / "report.json").read_text())["previous_sense_ids_missing"] is None


def test_build_counts_sense_ids_missing_from_previous_release(cache):
    out = cache / "out"
    assert main(_args(cache, "build", "--data-version", "20261208.1", "--out", str(out))) == 0
    previous = cache / "previous.sqlite"
    shutil.copy(out / "dictionary.sqlite", previous)
    con = sqlite3.connect(previous)
    entry_id = con.execute("SELECT entry_id FROM senses LIMIT 1").fetchone()[0]
    con.execute("INSERT INTO senses VALUES (1, ?, 99, NULL, 'gone', NULL, NULL, 0)", (entry_id,))
    con.commit()
    con.close()
    args = ["build", "--data-version", "20261208.2", "--out", str(out), "--previous", str(previous)]
    assert main(_args(cache, *args)) == 0
    assert json.loads((out / "report.json").read_text())["previous_sense_ids_missing"] == 1


def test_chunks_command_writes_chunks(cache):
    assert main(_args(cache, "chunks", "--limit", "3")) == 0
    chunk = json.loads((cache / "work" / "chunks" / "0001.json").read_text())
    assert [i["headword"] for i in chunk["items"]][:2] == ["bank", "bank"]


def test_validate_command(cache, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert main(["validate", "--kind", "enriched", str(bad)]) == 1
