from pathlib import Path

import pytest

from dilibook_dict.filters import keep_sense
from dilibook_dict.models import SourceSense
from dilibook_dict.text import clean_gloss
from dilibook_dict.wiktionary_en import iter_raw_entries

SAMPLE = Path(__file__).parent / "fixtures" / "en_sample.jsonl"


@pytest.fixture(scope="module")
def entries():
    return {(e.headword, e.pos): e for e in iter_raw_entries(SAMPLE)}


def test_bank_noun_and_verb_are_separate_entries(entries):
    noun, verb = entries[("bank", "noun")], entries[("bank", "verb")]
    assert [s.gloss for s in noun.senses] == [
        "An institution where one can place and borrow money and take care of financial affairs",
        "The edge of a river, lake, or other watercourse",
        "A branch office of such an institution",
        "A building of such an institution",
    ]
    assert [s.gloss for s in verb.senses] == ["To deal with a bank or financial institution"]


def test_went_is_form_of_go(entries):
    went = entries[("went", "verb")]
    assert went.form_of == "go"
    assert went.senses == []


def test_lemma_forms_collected(entries):
    assert "children" in entries[("child", "noun")].forms
    assert entries[("run", "verb")].forms == ["runs", "ran"]


def test_ipa_uk_and_us(entries):
    bank = entries[("bank", "noun")]
    assert (bank.ipa_uk, bank.ipa_us) == ("/bæŋk/", "/beɪŋk/")
    child = entries[("child", "noun")]
    assert (child.ipa_uk, child.ipa_us) == ("/t͡ʃaɪld/", "/t͡ʃaɪld/")
    run = entries[("run", "verb")]
    assert (run.ipa_uk, run.ipa_us) == ("/ɹʌn/", "/ɹʌn/")


def test_archaic_sense_dropped(entries):
    glosses = [s.gloss for s in entries[("set", "noun")].senses]
    assert glosses == ["A group of things that belong together"]
    assert [s.gloss for s in entries[("may", "verb")].senses] == ["Used to express possibility"]


def test_other_language_skipped(entries):
    assert len([k for k in entries if k[0] == "bank"]) == 2


def test_proper_nouns_parsed_as_nouns_for_selection_to_judge(entries):
    assert ("May", "noun") in entries
    assert all(pos != "name" for _, pos in entries)


def test_vi_translations_attached_to_sense(entries):
    senses = entries[("bank", "noun")].senses
    assert senses[0].vi_translations == ["ngân hàng"]
    assert senses[1].vi_translations == ["bờ"]
    assert senses[2].vi_translations == []
    assert senses[3].vi_translations == ["tòa nhà ngân hàng"]


def test_wiktionary_examples_but_not_quotations(entries):
    examples = entries[("bank", "noun")].senses[0].examples
    assert [x.text_en for x in examples] == ["I need to go to the bank to deposit this."]
    assert examples[0].source == "wiktionary"


def test_clean_gloss():
    assert clean_gloss("[[money|Money]] kept {{lb|en|x}}.") == "Money kept"
    assert clean_gloss("") is None
    assert clean_gloss("Alternative form of colour") is None


def test_keep_sense_drops_form_of():
    sense = SourceSense(source_id="x", gloss="past of go", tags=("form-of",), topics=())
    assert not keep_sense(sense)


def test_obsolete_and_alternative_spellings_not_forms(entries):
    assert entries[("child", "noun")].forms == ["children"]


def test_interleaved_etymologies_merge_per_pos():
    keys = [(e.headword, e.pos) for e in iter_raw_entries(SAMPLE)]
    assert len(keys) == len(set(keys))


def test_article_kept_as_determiner(entries):
    assert ("the", "det") in entries


def test_prep_phrase_and_postposition_kept(entries):
    assert ("at least", "phrase") in entries
    assert ("ago", "adv") in entries


def test_letter_name_senses_dropped():
    sense = SourceSense(source_id="x", gloss="The name of the Latin script letter U/u", tags=(), topics=())
    assert not keep_sense(sense)


def test_form_of_line_does_not_hide_a_real_lemma(entries):
    run = entries[("run", "verb")]
    assert run.form_of is None
    assert run.senses


def test_mixed_line_keeps_its_form_target():
    from dilibook_dict.wiktionary_en import _parse
    data = {"word": "is", "pos": "verb", "senses": [
        {"glosses": ["third-person singular of be"], "tags": ["form-of"], "form_of": [{"word": "be"}]},
        {"glosses": ["Used in phrases with existential there."]}]}
    entry, _ = _parse(data)
    assert entry.form_of == "be"
    assert [s.gloss for s in entry.senses] == ["Used in phrases with existential there"]


def test_line_with_own_senses_keeps_them(entries):
    go = entries[("go", "verb")]
    assert [s.gloss for s in go.senses] == ["To move through space"]
    assert go.forms == ["goes"]


def test_pointer_and_name_glosses_dropped():
    for gloss in ("See lights (“lungs”)", "A surname", "A surname from Middle English",
                  "A female given name, usually pet name for Mary", "A male given name"):
        assert clean_gloss(gloss) is None, gloss
    assert clean_gloss("Seeing is believing") == "Seeing is believing"
