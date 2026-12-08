import json
from pathlib import Path

import jsonschema
import pytest

from dilibook_dict.chunks import load_schema, write_new_chunks
from dilibook_dict.ids import entry_key, source_id
from dilibook_dict.merge import merge_basic
from dilibook_dict.models import Example, RawEntry, SourceSense
from dilibook_dict.select import Selection


def _raw(word, pos, n=1):
    senses = [SourceSense(source_id(word, pos, f"{word} {i}"), f"{word} {i}", ("tag",), ("topic",),
                          [Example(f"{word} ex {i}", None, "wiktionary")], [f"vi {i}"]) for i in range(n)]
    return RawEntry(word, pos, senses, "/uk/", "/us/", [], None)


def _build(words):
    raws = [_raw(*w) for w in words]
    ranks = {entry_key(r.headword, r.pos): i + 1 for i, r in enumerate(raws)}
    entries = merge_basic(Selection(raws, {}, ranks), {}, {}, {}, {})
    return entries, {entry_key(r.headword, r.pos): r for r in raws}


def _read(paths):
    return [json.loads(p.read_text(encoding="utf-8")) for p in paths]


def test_chunks_group_all_pos_of_a_headword(tmp_path):
    entries, raw = _build([("a", "noun"), ("b", "noun"), ("a", "verb"), ("c", "noun")])
    chunks = _read(write_new_chunks(entries, raw, tmp_path, size=1))
    assert [[i["key"] for i in c["items"]] for c in chunks] == [["a|noun", "a|verb"], ["b|noun"], ["c|noun"]]
    assert [c["chunk"] for c in chunks] == ["0001", "0002", "0003"]


def test_chunks_most_frequent_first(tmp_path):
    entries, raw = _build([("x", "noun"), ("y", "noun"), ("z", "noun")])
    [chunk] = _read(write_new_chunks(entries, raw, tmp_path, size=50))
    assert [i["headword"] for i in chunk["items"]] == ["x", "y", "z"]


def test_existing_chunks_never_rewritten(tmp_path):
    entries, raw = _build([("x", "noun"), ("y", "noun")])
    [first] = write_new_chunks(entries, raw, tmp_path, size=50)
    before = first.read_bytes()
    more, more_raw = _build([("x", "noun"), ("y", "noun"), ("z", "noun"), ("w", "noun")])
    added = write_new_chunks(more, more_raw, tmp_path, size=1)
    assert first.read_bytes() == before
    assert [p.name for p in added] == ["0002.json", "0003.json"]
    assert [c["items"][0]["key"] for c in _read(added)] == ["z|noun", "w|noun"]
    assert write_new_chunks(more, more_raw, tmp_path, size=1) == []


def test_chunk_input_trimmed(tmp_path):
    entries, raw = _build([("set", "noun", 12)])
    [chunk] = _read(write_new_chunks(entries, raw, tmp_path))
    item = chunk["items"][0]
    assert len(item["senses"]) == 8
    assert set(item) == {"key", "headword", "pos", "cefr", "senses", "vi_general", "tatoeba"}
    assert set(item["senses"][0]) == {"source_id", "gloss", "tags", "examples", "vi_candidates"}
    assert item["senses"][0]["examples"] == ["set ex 0"]
    assert item["senses"][0]["vi_candidates"] == ["vi 0"]


def _enriched(senses):
    return {"chunk": "0001", "tool": "claude", "model": "m", "items": [{"key": "bank|noun", "senses": senses}]}


SENSE = {"source_id": "0123456789abcdef", "guideword": "money", "definition_en": "a business that keeps money",
         "meaning_vi": "ngân hàng", "cefr": "A2", "example": {"en": "The bank is open.", "vi": "Ngân hàng mở cửa.",
                                                               "source": "generated"}}


def test_schemas_accept_and_reject():
    schema = load_schema("enriched")
    jsonschema.validate(_enriched([SENSE]), schema)
    for bad in (
        _enriched([SENSE] * 7),
        _enriched([{k: v for k, v in SENSE.items() if k != "source_id"}]),
        _enriched([{**SENSE, "cefr": "D1"}]),
    ):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)
    review = {"chunk": "0001", "tool": "codex", "model": "m",
              "items": [{"key": "bank|noun", "senses": [{"source_id": "0123456789abcdef", "verdict": "ok", "reason": ""}]}]}
    jsonschema.validate(review, load_schema("reviewed"))
    review["items"][0]["senses"][0]["verdict"] = "maybe"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(review, load_schema("reviewed"))
