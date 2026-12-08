from pathlib import Path

from dilibook_dict.cefr import load_cefr
from dilibook_dict.frequency import rank_of
from dilibook_dict.ids import source_id
from dilibook_dict.models import RawEntry, SourceSense
from dilibook_dict.select import select_headwords
from dilibook_dict.wiktionary_en import iter_raw_entries

FIXTURES = Path(__file__).parent / "fixtures"


def _entry(word, pos="noun", form_of=None, forms=(), glosses=None, satellite=()):
    glosses = ([] if form_of else ["g"]) if glosses is None else list(glosses)
    senses = [SourceSense(source_id(word, pos, g), g, (), ()) for g in glosses]
    return RawEntry(word, pos, senses, forms=list(forms), form_targets=[form_of] if form_of else [],
                    satellites={source_id(word, pos, g) for g in satellite})


def _form(word, pos, target):
    return RawEntry(word, pos, [], form_targets=[target])


def _extra():
    return [
        _entry("go", "verb", forms=["goes", "went", "gone"]),
        _entry("I", "pron"),
        _entry("Polish", "adj"),
        _entry("polish", "verb"),
        _entry("quixotic", "adj"),
        _entry("look after", "verb"),
        _entry("quixotic gallimaufry", "phrase"),
        _entry("of a", "phrase"),
        _entry("computer science", "noun"),
        _entry("give up", "verb"),
        _entry("CD player", "noun"),
        _entry("wheelstanding", "noun", forms=["i", "a"]),
    ]


def _select(limit=30_000, cefr=None):
    entries = list(iter_raw_entries(FIXTURES / "en_sample.jsonl")) + _extra()
    return select_headwords(lambda: iter(entries), cefr or {}, limit=limit)


def _keys(selection):
    return {f"{e.headword}|{e.pos}" for e in selection.entries}


def test_form_entries_never_selected():
    selection = _select()
    assert not any(e.headword in {"went", "children"} for e in selection.entries)
    assert selection.forms["went"] == ["go"]
    assert selection.forms["children"] == ["child"]


def test_proper_nouns_excluded_but_i_kept():
    keys = _keys(_select())
    assert "may|verb" in keys
    assert "I|pron" in keys
    assert "polish|verb" in keys
    assert not any(k.startswith(("May|", "Polish|")) for k in keys)


def test_capitalised_words_kept_when_in_cefr_lists():
    cefr = load_cefr(FIXTURES / "cefrj_sample.csv", FIXTURES / "octanove_sample.csv")
    assert cefr["May|noun"] == "A1"
    assert cefr["Internet|noun"] == cefr["internet|noun"] == "A1"
    keys = _keys(_select(cefr=cefr))
    assert "May|noun" in keys
    assert "may|verb" in keys
    assert not any(k.startswith("Polish|") for k in keys)


def test_limit_counts_headwords_not_entries():
    full = _select()
    singles = {e.headword for e in full.entries if " " not in e.headword}
    order = sorted(singles, key=lambda w: full.ranks[f"{w}|" + next(
        e.pos for e in full.entries if e.headword == w)])
    limit = order.index("bank") + 1
    selection = _select(limit=limit)
    assert len({e.headword for e in selection.entries if " " not in e.headword}) == limit
    assert {"bank|noun", "bank|verb"} <= _keys(selection)


def test_cefr_words_added_beyond_limit():
    cefr = load_cefr(FIXTURES / "cefrj_sample.csv", FIXTURES / "octanove_sample.csv")
    assert cefr["quixotic|adj"] == "C2"
    assert cefr["bank|noun"] == "A1"
    assert cefr["am|adv"] == "A1"
    assert cefr["can|verb"] == "A1"
    keys = _keys(_select(limit=3, cefr=cefr))
    assert "quixotic|adj" in keys
    assert "child|noun" in keys


def test_multiword_kept_when_frequent():
    keys = _keys(_select())
    assert "look after|verb" in keys
    assert "quixotic gallimaufry|phrase" not in keys


def test_rank_is_best_of_lemma_and_forms():
    selection = _select()
    assert selection.ranks["child|noun"] == min(rank_of("child"), rank_of("children"))
    assert selection.ranks["child|noun"] == rank_of("children")
    assert selection.ranks["bank|noun"] == selection.ranks["bank|verb"]


def test_dev_build_can_skip_cefr_extras():
    cefr = load_cefr(FIXTURES / "cefrj_sample.csv", FIXTURES / "octanove_sample.csv")
    entries = list(iter_raw_entries(FIXTURES / "en_sample.jsonl")) + _extra()
    selection = select_headwords(entries, cefr, limit=3, include_all_cefr=False)
    assert len({e.headword for e in selection.entries}) == 3
    assert "quixotic|adj" not in _keys(selection)


def test_function_word_phrases_dropped():
    assert "of a|phrase" not in _keys(_select())


def test_rank_borrowed_only_from_confirmed_forms():
    assert "wheelstanding|noun" not in _keys(_select())


def test_word_that_is_a_lemma_lends_no_rank():
    entries = list(iter_raw_entries(FIXTURES / "en_sample.jsonl")) + [
        _entry("thee", "pron"), _form("the", "pron", "thee"),
        _entry("me", "pron"), _entry("methyl", "noun"), _form("Me", "noun", "methyl")]
    selection = select_headwords(entries, {})
    assert selection.ranks["thee|pron"] == rank_of("thee")
    assert selection.ranks["methyl|noun"] == rank_of("methyl")
    assert "Me" not in selection.forms


def test_only_cefr_phrases_and_phrasal_verbs_kept():
    cefr = {"CD player|noun": "A1"}
    keys = _keys(_select(cefr=cefr))
    assert {"give up|verb", "look after|verb", "CD player|noun"} <= keys
    assert "computer science|noun" not in keys


def test_phrases_do_not_count_toward_limit():
    selection = _select(limit=2)
    singles = {e.headword for e in selection.entries if " " not in e.headword}
    assert len(singles) == 2
    assert "look after|verb" in _keys(selection)


def test_inflection_whose_senses_are_all_satellites_is_a_form():
    be = _entry("be", "verb", forms=["is", "was"])
    is_ = _entry("is", "verb", form_of="be", glosses=["existential"], satellite=["existential"])
    go = _entry("go", "verb", forms=["goes"])
    selection = select_headwords([be, is_, go], {})
    assert "is|verb" not in _keys(selection)
    assert selection.forms["is"] == ["be"]
    assert "go|verb" in _keys(selection)


def test_form_goes_to_most_frequent_target_first():
    entries = [_entry("bee", "noun"), _form("been", "noun", "bee"), _entry("be", "verb"), _form("been", "verb", "be")]
    selection = select_headwords(entries, {})
    assert selection.forms["been"] == ["be", "bee"]
    assert selection.ranks["bee|noun"] == rank_of("bee")


def test_single_letters_not_ranked():
    keys = _keys(select_headwords([_entry("x", "noun"), _entry("i", "noun"), _entry("a", "det")], {}))
    assert keys == {"a|det"}


def test_phrasal_verbs_on_auxiliaries_dropped():
    keys = _keys(select_headwords([_entry("have on", "verb"), _entry("will on", "verb"), _entry("give up", "verb")], {}))
    assert keys == {"give up|verb"}


def test_form_that_is_also_a_headword_still_links_to_its_lemma():
    entries = [_entry("run", "verb"), _entry("ran", "noun"), _form("ran", "verb", "run"),
               _entry("find", "verb"), _entry("found", "verb", glosses=["to establish"]), _form("found", "verb", "find")]
    selection = select_headwords(entries, {})
    assert selection.forms["ran"] == ["run"]
    assert selection.forms["found"] == ["find"]
    assert {"ran|noun", "found|verb"} <= _keys(selection)


def test_plural_with_only_satellite_senses_is_a_form():
    entries = [_entry("boy"), _entry("boys", form_of="boy", glosses=["The testicles"], satellite=["The testicles"])]
    selection = select_headwords(entries, {})
    assert _keys(selection) == {"boy|noun"}
    assert selection.forms["boys"] == ["boy"]
    assert selection.ranks["boy|noun"] == min(rank_of("boy"), rank_of("boys"))


def test_cefr_listed_form_stays_a_headword_and_links():
    people = _entry("people", form_of="person", glosses=["Persons", "A nation"], satellite=["Persons", "A nation"])
    selection = select_headwords([_entry("person"), people], {"people|noun": "A1"})
    assert "people|noun" in _keys(selection)
    entry = next(e for e in selection.entries if e.headword == "people")
    assert [s.gloss for s in entry.senses] == ["Persons", "A nation"]
    assert selection.forms["people"] == ["person"]


def test_homograph_keeps_only_its_lemma_senses_and_links():
    saw = _entry("saw", "verb", form_of="see", glosses=["To cut", "leftover"], satellite=["leftover"])
    selection = select_headwords([_entry("see", "verb"), saw], {})
    entry = next(e for e in selection.entries if e.headword == "saw")
    assert [s.gloss for s in entry.senses] == ["To cut"]
    assert selection.forms["saw"] == ["see"]


def test_form_of_several_lemmas_lists_them_all():
    entries = [_entry("life"), _entry("live", "verb"), _form("lives", "noun", "life"), _form("lives", "verb", "live")]
    selection = select_headwords(entries, {})
    assert set(selection.forms["lives"]) == {"life", "live"}
    assert selection.forms["lives"][0] == min(("life", "live"), key=rank_of)


def test_listed_form_does_not_override_form_of_targets():
    entries = [_entry("go", "verb", forms=["went"]), _entry("gan", "verb", forms=["went"]), _form("went", "verb", "go")]
    selection = select_headwords(entries, {})
    assert selection.forms["went"] == ["go"]
