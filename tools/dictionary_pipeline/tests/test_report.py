import json

from dilibook_dict.ai_apply import ApplyResult
from dilibook_dict.models import Entry, Example, Sense
from dilibook_dict.report import write_report


def _sense(n, vi=None, reviewed=False):
    return Sense(n, f"{n:016x}", 1, None, f"def {n}", vi, None, reviewed, [Example("Ex <b>.", "Ví dụ.", "tatoeba")])


def _entries():
    return [
        Entry(1, "bank|noun", "bank", "noun", "/uk/", "/us/", "A1", 1, "full", None,
              [_sense(1, "ngân hàng", True), _sense(2, "bờ", False)]),
        Entry(2, "bank|verb", "bank", "verb", "/uk/", None, None, 2, "basic", "gửi", [_sense(3)]),
        Entry(3, "run|verb", "run", "verb", None, None, "A1", 3, "basic", None, [_sense(4)]),
        Entry(4, "go|verb", "go", "verb", None, "/us/", "A1", 4, "basic", None, [_sense(5, "đi")]),
    ]


def test_report_numbers(tmp_path):
    apply = ApplyResult(entries=_entries(), upgraded=1, rejected=[("set|noun", "unknown source_id")])
    report = write_report(_entries(), apply, tmp_path)
    assert report["headwords"] == 3
    assert report["entries"] == 4
    assert report["senses"] == 5
    assert report["tiers"] == {"basic": 3, "full": 1}
    assert report["senses_with_vi_pct"] == 60.0
    assert report["entries_with_any_vi_pct"] == 75.0
    assert report["ipa_uk_pct"] == 50.0
    assert report["ipa_us_pct"] == 50.0
    assert report["cefr_pct"] == 75.0
    assert report["doubtful_pct"] == 50.0
    assert report["rejected"] == [["set|noun", "unknown source_id"]]
    assert sorted(report["sample"]) == sorted(e.key for e in _entries())
    assert write_report(_entries(), apply, tmp_path / "again")["sample"] == report["sample"]
    assert json.loads((tmp_path / "report.json").read_text()) == report
    html = (tmp_path / "report.html").read_text()
    assert "ngân hàng" in html and "Ex &lt;b&gt;." in html
