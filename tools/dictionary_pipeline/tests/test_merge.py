from dilibook_dict.ids import entry_key, int_id, source_id
from dilibook_dict.merge import merge_basic
from dilibook_dict.models import Example, RawEntry, SourceSense
from dilibook_dict.select import Selection
from dilibook_dict.vi_match import assign_vi


def _sense(word, pos, gloss, vi=(), examples=()):
    return SourceSense(source_id(word, pos, gloss), gloss, (), (),
                       [Example(x, None, "wiktionary") for x in examples], list(vi))


def _selection(*entries, ranks=None, forms=None):
    ranks = ranks or {entry_key(e.headword, e.pos): i + 1 for i, e in enumerate(entries)}
    return Selection(list(entries), forms or {}, ranks)


PAIR = Example("The bank is closed.", "Ngân hàng đóng cửa.", "tatoeba")


def _merge(selection, vi=None, cefr=None, relations=None, pairs=None):
    return merge_basic(selection, vi or {}, cefr or {}, relations or {}, pairs or {})


def test_basic_keeps_at_most_four_senses():
    entry = RawEntry("set", "noun", [_sense("set", "noun", f"gloss {i}") for i in range(7)])
    [merged] = _merge(_selection(entry))
    assert [s.definition_en for s in merged.senses] == [f"gloss {i}" for i in range(4)]
    assert [s.ord for s in merged.senses] == [1, 2, 3, 4]
    assert merged.tier == "basic"


def test_basic_senses_unreviewed():
    entry = RawEntry("set", "noun", [_sense("set", "noun", "a group")])
    [merged] = _merge(_selection(entry))
    assert all(s.reviewed is False for s in merged.senses)


def test_sense_ids_from_source():
    entry = RawEntry("set", "noun", [_sense("set", "noun", "a group")])
    [merged] = _merge(_selection(entry))
    assert merged.senses[0].id == int_id(merged.senses[0].source_id)
    assert merged.senses[0].source_id == source_id("set", "noun", "a group")
    assert merged.id == int_id("set|noun")


def test_vi_from_translation_table_first():
    senses = [_sense("bank", "noun", "money place", vi=["ngân hàng", "nhà băng"]), _sense("bank", "noun", "edge")]
    meanings, general = assign_vi(senses, ["bờ"])
    assert meanings[senses[0].source_id] == "ngân hàng, nhà băng"
    assert senses[1].source_id not in meanings
    assert general == "bờ"


def test_single_sense_gets_vi_wiktionary_glosses():
    senses = [_sense("child", "noun", "young person")]
    meanings, general = assign_vi(senses, ["đứa trẻ", "con", "đứa bé"])
    assert meanings[senses[0].source_id] == "đứa trẻ; con"
    assert general == "đứa bé"


def test_unmatched_vi_becomes_general_meaning():
    entry = RawEntry("bank", "noun", [_sense("bank", "noun", "money place"), _sense("bank", "noun", "edge")])
    [merged] = _merge(_selection(entry), vi={"bank|noun": ["bờ (sông, hồ)", "ngân hàng"]})
    assert merged.senses[0].meaning_vi == "bờ (sông, hồ)"
    assert merged.senses[1].meaning_vi is None
    assert merged.meaning_vi == "ngân hàng"


def test_tatoeba_on_sense_only_when_single_sense():
    single = RawEntry("bank", "noun", [_sense("bank", "noun", "money place")])
    [merged] = _merge(_selection(single), pairs={"bank": [PAIR]})
    assert merged.senses[0].examples == [PAIR]
    assert merged.tatoeba == []
    several = RawEntry("bank", "noun", [_sense("bank", "noun", "money place"), _sense("bank", "noun", "edge")])
    [merged] = _merge(_selection(several), pairs={"bank": [PAIR]})
    assert all(s.examples == [] for s in merged.senses)
    assert merged.tatoeba == [PAIR]


def test_tatoeba_not_placed_when_word_has_several_parts_of_speech():
    noun = RawEntry("bank", "noun", [_sense("bank", "noun", "money place")])
    verb = RawEntry("bank", "verb", [_sense("bank", "verb", "deposit")])
    merged = _merge(_selection(noun, verb), pairs={"bank": [PAIR]})
    assert all(e.tatoeba == [PAIR] and e.senses[0].examples == [] for e in merged)


def test_wiktionary_example_kept_first():
    entry = RawEntry("bank", "noun", [_sense("bank", "noun", "money place", examples=["First.", "Second."])])
    [merged] = _merge(_selection(entry), pairs={"bank": [PAIR]})
    assert [x.text_en for x in merged.senses[0].examples] == ["First."]
    assert merged.tatoeba == [PAIR]


def test_entry_fields_filled():
    entry = RawEntry("child", "noun", [_sense("child", "noun", "young person")], "/uk/", "/us/")
    [merged] = _merge(
        _selection(entry, ranks={"child|noun": 42}, forms={"children": "child", "went": "go"}),
        cefr={"child|noun": "A1"},
        relations={"child|noun": (["kid"], ["adult"])},
    )
    assert (merged.freq_rank, merged.cefr, merged.ipa_uk, merged.ipa_us) == (42, "A1", "/uk/", "/us/")
    assert merged.forms == ["children"]
    assert (merged.synonyms, merged.antonyms) == (["kid"], ["adult"])


def test_sorted_by_rank_then_headword():
    a = RawEntry("b", "noun", [_sense("b", "noun", "x")])
    b = RawEntry("a", "noun", [_sense("a", "noun", "x")])
    merged = _merge(_selection(a, b, ranks={"b|noun": 1, "a|noun": 1}))
    assert [e.headword for e in merged] == ["a", "b"]


def test_vi_wiktionary_gloss_preferred_when_it_matches_a_sense():
    senses = [_sense("bank", "noun", "money place", vi=["ngân hàng"]), _sense("bank", "noun", "edge", vi=["bờ"])]
    meanings, general = assign_vi(senses, ["bờ (sông, hồ)", "ngân hàng, nhà băng", "đê"])
    assert meanings[senses[0].source_id] == "ngân hàng, nhà băng"
    assert meanings[senses[1].source_id] == "bờ (sông, hồ)"
    assert general == "đê"


def test_first_sense_takes_first_unused_vi_gloss_by_order():
    senses = [_sense("good", "noun", "the opposite of evil"), _sense("good", "noun", "merchandise")]
    meanings, general = assign_vi(senses, ["điều thiện, điều tốt", "lợi ích"])
    assert meanings[senses[0].source_id] == "điều thiện, điều tốt"
    assert senses[1].source_id not in meanings
    assert general == "lợi ích"


def test_no_order_guess_when_another_sense_has_table_evidence():
    senses = [_sense("bank", "noun", "money place"), _sense("bank", "noun", "branch", vi=["ngân hàng"])]
    meanings, general = assign_vi(senses, ["đê, gờ, ụ (đất, đá)", "nhà ngân hàng"])
    assert senses[0].source_id not in meanings
    assert meanings[senses[1].source_id] == "nhà ngân hàng"
    assert general == "đê, gờ, ụ (đất, đá)"


def test_capitalised_headword_keeps_only_first_sense():
    entry = RawEntry("May", "noun", [_sense("May", "noun", "the fifth month"), _sense("May", "noun", "Theresa May")])
    [merged] = _merge(_selection(entry))
    assert [s.definition_en for s in merged.senses] == ["the fifth month"]
