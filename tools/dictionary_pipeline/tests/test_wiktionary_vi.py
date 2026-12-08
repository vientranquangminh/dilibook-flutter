from pathlib import Path

import pytest

from dilibook_dict.wiktionary_vi import load_vi_glosses

SAMPLE = Path(__file__).parent / "fixtures" / "vi_sample.jsonl"


@pytest.fixture(scope="module")
def glosses():
    return load_vi_glosses(SAMPLE)


def test_english_word_glosses_loaded(glosses):
    assert glosses["bank|noun"] == ["bờ (sông, hồ)", "ngân hàng"]


def test_vietnamese_pos_names_mapped(glosses):
    for key in ("bank|verb", "big|adj", "quickly|adv", "under|prep", "she|pron", "and|conj", "oh|intj"):
        assert key in glosses


def test_non_english_entries_skipped(glosses):
    assert not any(key.startswith("bàn|") for key in glosses)


def test_markup_cleaned(glosses):
    assert glosses["bank|verb"] == ["gửi tiền vào ngân hàng"]
    assert glosses["money|noun"] == ["tiền bạc"]


def test_transitive_and_intransitive_verbs_merge_and_proper_nouns_skipped(glosses):
    assert glosses["run|verb"] == ["chạy", "cho chạy"]
    assert not any(key.startswith("London|") for key in glosses)
