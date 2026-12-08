from pathlib import Path

from dilibook_dict.wordnet import load_relations

SAMPLE = Path(__file__).parent / "fixtures" / "oewn_sample.xml"
KEYS = {"big|adj", "small|adj", "large|adj"}


def test_synonyms_from_synset():
    assert load_relations(SAMPLE, KEYS)["big|adj"][0] == ["large"]
    assert load_relations(SAMPLE, KEYS)["small|adj"][0] == ["little"]


def test_antonyms():
    relations = load_relations(SAMPLE, KEYS)
    assert relations["big|adj"][1] == ["small"]
    assert relations["small|adj"][1] == ["big"]


def test_word_not_its_own_synonym():
    relations = load_relations(SAMPLE, KEYS)
    assert all(key.split("|")[0] not in syn for key, (syn, _) in relations.items())


def test_only_requested_keys_returned():
    assert set(load_relations(SAMPLE, {"big|adj"})) == {"big|adj"}
