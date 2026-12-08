import json

import pytest

from dilibook_dict.ai_apply import apply_ai, validate_file
from dilibook_dict.chunks import write_new_chunks
from dilibook_dict.ids import entry_key, int_id, source_id
from dilibook_dict.merge import merge_basic
from dilibook_dict.models import RawEntry, SourceSense
from dilibook_dict.select import Selection

GLOSSES = ["money place", "river edge", "a row of things"]


@pytest.fixture
def setup(tmp_path):
    raws = [
        RawEntry("bank", "noun", [SourceSense(source_id("bank", "noun", g), g, (), ()) for g in GLOSSES]),
        RawEntry("run", "verb", [SourceSense(source_id("run", "verb", "move fast"), "move fast", (), ())]),
    ]
    ranks = {entry_key(r.headword, r.pos): i + 1 for i, r in enumerate(raws)}
    entries = merge_basic(Selection(raws, {}, ranks), {}, {}, {}, {})
    write_new_chunks(entries, {entry_key(r.headword, r.pos): r for r in raws}, tmp_path)
    return entries, tmp_path


def sid(gloss, word="bank", pos="noun"):
    return source_id(word, pos, gloss)


def _sense(source, guide="money", meaning="ngân hàng"):
    return {"source_id": source, "guideword": guide, "definition_en": f"a {guide} sense",
            "meaning_vi": meaning, "cefr": "A2",
            "example": {"en": "Go to the bank.", "vi": "Đi ngân hàng.", "source": "generated"}}


def _write(work, kind, items, chunk="0001", raw=None):
    folder = work / kind
    folder.mkdir(exist_ok=True)
    body = raw if raw is not None else json.dumps(
        {"chunk": chunk, "tool": "claude" if kind == "enriched" else "codex", "model": "m", "items": items})
    (folder / f"{chunk}.json").write_text(body, encoding="utf-8")


def _by_key(result):
    return {e.key: e for e in result.entries}


def test_valid_enriched_upgrades_entry_to_full(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place"))]}])
    result = apply_ai(entries, work)
    bank = _by_key(result)["bank|noun"]
    assert bank.tier == "full"
    assert (bank.senses[0].guideword, bank.senses[0].definition_en) == ("money", "a money sense")
    assert bank.senses[0].id == int_id(sid("money place")) == entries[0].senses[0].id
    assert bank.senses[0].examples[0].text_vi == "Đi ngân hàng."
    assert result.upgraded == 1
    assert _by_key(result)["run|verb"].tier == "basic"


def test_review_ok_sets_reviewed_and_doubtful_does_not(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place")), _sense(sid("river edge"), "river", "bờ")]}])
    _write(work, "reviewed", [{"key": "bank|noun", "senses": [
        {"source_id": sid("money place"), "verdict": "ok", "reason": ""},
        {"source_id": sid("river edge"), "verdict": "doubtful", "reason": "x"}]}])
    bank = _by_key(apply_ai(entries, work))["bank|noun"]
    assert [s.reviewed for s in bank.senses] == [True, False]


def test_missing_review_leaves_unreviewed(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place"))]}])
    assert _by_key(apply_ai(entries, work))["bank|noun"].senses[0].reviewed is False


def test_unknown_source_id_rejects_entry(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense("0123456789abcdef")]},
                              {"key": "run|verb", "senses": [_sense(sid("move fast", "run", "verb"), "move")]}])
    result = apply_ai(entries, work)
    assert _by_key(result)["bank|noun"].tier == "basic"
    assert _by_key(result)["run|verb"].tier == "full"
    assert [k for k, _ in result.rejected] == ["bank|noun"]


def test_too_many_senses_rejects_only_that_entry(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place"))] * 7},
                              {"key": "run|verb", "senses": [_sense(sid("move fast", "run", "verb"), "move")]}])
    result = apply_ai(entries, work)
    assert _by_key(result)["bank|noun"].tier == "basic"
    assert _by_key(result)["run|verb"].tier == "full"
    assert [k for k, _ in result.rejected] == ["bank|noun"]


def test_unknown_key_rejected(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "ghost|noun", "senses": [_sense(sid("x", "ghost"))]}])
    result = apply_ai(entries, work)
    assert result.upgraded == 0
    assert [k for k, _ in result.rejected] == ["ghost|noun"]


def test_invalid_json_file_rejected_whole_file(setup):
    entries, work = setup
    _write(work, "enriched", None, raw="{not json")
    result = apply_ai(entries, work)
    assert result.upgraded == 0
    assert result.rejected[0][0] == "enriched/0001.json"
    assert validate_file(work / "enriched" / "0001.json", "enriched")


def test_dropped_senses_removed(setup):
    entries, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("river edge"), "river", "bờ")]}])
    bank = _by_key(apply_ai(entries, work))["bank|noun"]
    assert [s.source_id for s in bank.senses] == [sid("river edge")]
    assert [s.ord for s in bank.senses] == [1]


def test_validate_file_accepts_valid(setup):
    _, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place"))]}])
    assert validate_file(work / "enriched" / "0001.json", "enriched") == []


def test_validate_against_chunk_catches_unknown_keys_and_source_ids(setup):
    _, work = setup
    _write(work, "enriched", [{"key": "bank|noun", "senses": [_sense(sid("money place")), _sense("fedcba9876543210")]},
                              {"key": "set|noun", "senses": [_sense(sid("money place"))]},
                              {"key": "run|verb", "senses": [_sense(sid("move fast", "run", "verb"))]}])
    path = work / "enriched" / "0001.json"
    assert validate_file(path, "enriched") == []
    errors = validate_file(path, "enriched", chunk=work / "chunks" / "0001.json")
    assert errors == ["items[0]: unknown source_id fedcba9876543210", "items[1]: unknown key set|noun"]
