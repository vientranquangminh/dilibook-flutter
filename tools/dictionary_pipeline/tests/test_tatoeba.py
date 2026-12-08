import zipfile
from pathlib import Path

from dilibook_dict.tatoeba import load_pairs

SAMPLE = Path(__file__).parent / "fixtures" / "tatoeba_sample.tsv"
FORMS = {"went": ["go"], "goes": ["gone", "go"], "children": ["child"]}
HEADWORDS = {"go", "child", "home", "I"}


def test_pairs_found_through_forms():
    pairs = load_pairs(SAMPLE, FORMS, HEADWORDS)
    assert "She went home." in [p.text_en for p in pairs["go"]]
    assert pairs["child"][0].text_vi == "Bọn trẻ đang chơi."
    assert pairs["child"][0].source == "tatoeba"


def test_long_sentences_skipped():
    pairs = load_pairs(SAMPLE, FORMS, HEADWORDS)
    assert not any(len(p.text_en.split()) > 12 for p in pairs["I"])
    assert [p.text_en for p in pairs["I"]] == ["I go to school."]


def test_pairs_capped_at_three_shortest_first():
    pairs = load_pairs(SAMPLE, FORMS, HEADWORDS)
    assert [p.text_en for p in pairs["go"]] == ["Go.", "She went home.", "I go to school."]


def test_zip_export_is_read(tmp_path):
    archive = tmp_path / "vie-eng.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("_about.txt", "about")
        z.writestr("vie.txt", SAMPLE.read_text(encoding="utf-8"))
    assert load_pairs(archive, FORMS, HEADWORDS) == load_pairs(SAMPLE, FORMS, HEADWORDS)
