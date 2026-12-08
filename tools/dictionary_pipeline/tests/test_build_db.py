import gzip
import json
import sqlite3

import pytest

from dilibook_dict.build_db import build_database, gzip_copy
from dilibook_dict.ids import int_id, source_id
from dilibook_dict.models import Entry, Example, Sense
from dilibook_dict.sources import SourceRecord

PAIR = Example("Let's go.", "Đi nào.", "tatoeba")


def _entry(word, pos, rank, meaning=None, sense_vi=None):
    sid = source_id(word, pos, f"{word} gloss")
    sense = Sense(int_id(sid), sid, 1, None, f"{word} gloss", sense_vi, None, False,
                  [Example(f"A {word} example.", None, "wiktionary")])
    return Entry(int_id(f"{word}|{pos}"), f"{word}|{pos}", word, pos, "/uk/", "/us/", "A1", rank,
                 "basic", meaning, [sense], [], ["syn"], ["ant"], [PAIR])


ENTRIES = [_entry("go", "verb", 1, sense_vi="đi"), _entry("bank", "noun", 2, meaning="bờ", sense_vi="ngân hàng")]
FORMS = {"went": ["go"], "banks": ["bank"], "gos": ["go", "bank"]}
SOURCES = {"cefrj": SourceRecord("CEFR-J", "https://x", "c.csv", "ab", 3, "2026-12-08T00:00:00+00:00",
                                 "citation", "Tono")}


@pytest.fixture
def db(tmp_path):
    path = build_database(ENTRIES, FORMS, SOURCES, tmp_path / "d.sqlite", "20261208.1")
    con = sqlite3.connect(path)
    yield con
    con.close()


def test_tables_and_indexes_exist(db):
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
    assert {"meta", "entries", "senses", "examples", "relations", "forms", "search"} <= names
    assert {"idx_entries_headword", "idx_forms_form", "idx_senses_entry", "idx_examples_sense",
            "idx_relations_entry"} <= names


def test_meta_has_version_and_sources(db):
    meta = dict(db.execute("SELECT key, value FROM meta"))
    assert meta["data_version"] == "20261208.1"
    assert meta["built_at"]
    assert json.loads(meta["sources"])["cefrj"]["licence"] == "citation"


def test_forms_lookup(db):
    assert db.execute("SELECT entry_id FROM forms WHERE form='went'").fetchall() == [(int_id("go|verb"),)]


def test_form_of_several_lemmas_points_at_each(db):
    rows = db.execute("SELECT entry_id FROM forms WHERE form='gos' ORDER BY rowid").fetchall()
    assert rows == [(int_id("go|verb"),), (int_id("bank|noun"),)]


def test_fts_prefix_and_vietnamese(db):
    bank = int_id("bank|noun")
    assert db.execute("SELECT rowid FROM search WHERE search MATCH 'ban*'").fetchall() == [(bank,)]
    assert db.execute("SELECT rowid FROM search WHERE search MATCH 'ngan hang'").fetchall() == [(bank,)]


def test_entry_level_relations_and_tatoeba(db):
    bank = int_id("bank|noun")
    assert db.execute("SELECT kind, word FROM relations WHERE entry_id=? ORDER BY kind", (bank,)).fetchall() == [
        ("antonym", "ant"), ("synonym", "syn")]
    rows = db.execute("SELECT text_en, source FROM examples WHERE entry_id=? AND sense_id IS NULL", (bank,)).fetchall()
    assert rows == [("Let's go.", "tatoeba")]


def _dump(path):
    con = sqlite3.connect(path)
    tables = ["entries", "senses", "examples", "relations", "forms"]
    rows = {t: con.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall() for t in tables}
    rows["meta"] = con.execute("SELECT * FROM meta WHERE key != 'built_at' ORDER BY key").fetchall()
    con.close()
    return rows


def test_build_is_deterministic(tmp_path):
    a = build_database(ENTRIES, FORMS, SOURCES, tmp_path / "a.sqlite", "20261208.1")
    b = build_database(list(reversed(ENTRIES)), FORMS, SOURCES, tmp_path / "b.sqlite", "20261208.1")
    assert _dump(a) == _dump(b)


def test_gzip_name(tmp_path):
    path = build_database(ENTRIES, FORMS, SOURCES, tmp_path / "d.sqlite", "20261208.1")
    gz = gzip_copy(path)
    assert gz.name == "dictionary-v20261208.1.sqlite.gz"
    assert gzip.decompress(gz.read_bytes()) == path.read_bytes()
