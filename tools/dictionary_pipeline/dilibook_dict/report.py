"""Coverage report of a dictionary build, as JSON and a static HTML page."""

from __future__ import annotations

import json
import random
from html import escape
from pathlib import Path

from .ai_apply import ApplyResult
from .models import Entry

SAMPLE_SIZE = 100


def _pct(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def _numbers(entries: list[Entry], apply: ApplyResult, seed: int, previous_ids: set[int] | None) -> dict:
    senses = [s for e in entries for s in e.senses]
    full_senses = [s for e in entries if e.tier == "full" for s in e.senses]
    keys = sorted(e.key for e in entries)
    sample = random.Random(seed).sample(keys, min(SAMPLE_SIZE, len(keys)))
    return {
        "headwords": len({e.headword for e in entries}),
        "entries": len(entries),
        "senses": len(senses),
        "tiers": {"basic": sum(e.tier == "basic" for e in entries), "full": sum(e.tier == "full" for e in entries)},
        "senses_with_vi_pct": _pct(sum(bool(s.meaning_vi) for s in senses), len(senses)),
        "entries_with_any_vi_pct": _pct(
            sum(bool(e.meaning_vi) or any(s.meaning_vi for s in e.senses) for e in entries), len(entries)
        ),
        "ipa_uk_pct": _pct(sum(bool(e.ipa_uk) for e in entries), len(entries)),
        "ipa_us_pct": _pct(sum(bool(e.ipa_us) for e in entries), len(entries)),
        "cefr_pct": _pct(sum(bool(e.cefr) for e in entries), len(entries)),
        "doubtful_pct": _pct(sum(not s.reviewed for s in full_senses), len(full_senses)),
        "previous_sense_ids_missing": None if previous_ids is None
        else len(previous_ids - {s.id for s in senses}),
        "rejected": [list(r) for r in apply.rejected],
        "sample": sample,
    }


def _entry_html(entry: Entry) -> str:
    ipa = " ".join(f"{label} {escape(v)}" for label, v in (("UK", entry.ipa_uk), ("US", entry.ipa_us)) if v)
    parts = [
        f"<article><h2>{escape(entry.headword)} <small>{escape(entry.pos)} · {escape(entry.cefr or '–')}"
        f" · {entry.tier}</small></h2><p class=ipa>{ipa}</p>"
    ]
    if entry.meaning_vi:
        parts.append(f"<p class=vi>{escape(entry.meaning_vi)}</p>")
    parts.append("<ol>")
    for sense in entry.senses:
        guide = f"<b>{escape(sense.guideword)}</b> " if sense.guideword else ""
        vi = escape(sense.meaning_vi) if sense.meaning_vi else ""
        label = "" if sense.reviewed or not vi else " <i>chưa duyệt</i>"
        examples = "".join(
            f"<li>{escape(x.text_en)}<br><span class=vi>{escape(x.text_vi or '')}</span></li>" for x in sense.examples
        )
        parts.append(f"<li>{guide}{escape(sense.definition_en)}<p class=vi>{vi}{label}</p><ul>{examples}</ul></li>")
    parts.append("</ol>")
    if entry.tatoeba:
        pairs = "".join(f"<li>{escape(x.text_en)} — {escape(x.text_vi or '')}</li>" for x in entry.tatoeba)
        parts.append(f"<ul class=tatoeba>{pairs}</ul>")
    parts.append("</article>")
    return "".join(parts)


def _html(numbers: dict, entries: list[Entry]) -> str:
    by_key = {e.key: e for e in entries}
    rows = "".join(
        f"<tr><th>{escape(k)}</th><td>{escape(json.dumps(v, ensure_ascii=False))}</td></tr>"
        for k, v in numbers.items()
        if k not in ("sample", "rejected")
    )
    rejected = "".join(f"<li>{escape(k)}: {escape(r)}</li>" for k, r in numbers["rejected"])
    sample = "".join(_entry_html(by_key[k]) for k in numbers["sample"])
    return (
        "<!DOCTYPE html><html lang=vi><meta charset=utf-8><title>Dilibook dictionary report</title>"
        "<style>body{font-family:sans-serif;max-width:52rem;margin:auto;padding:1rem}"
        "small{color:#666;font-weight:normal}.vi{color:#05a}.ipa{color:#666}i{color:#999}"
        "article{border-top:1px solid #ddd;padding:.5rem 0}td,th{text-align:left;padding:.1rem .5rem}</style>"
        f"<h1>Dilibook dictionary report</h1><table>{rows}</table>"
        f"<h2>Rejected AI output</h2><ul>{rejected or '<li>none</li>'}</ul>"
        f"<h2>Sample entries</h2>{sample}</html>\n"
    )


def write_report(
    entries: list[Entry],
    apply: ApplyResult,
    out_dir: Path,
    seed: int = 8,
    name: str = "report",
    previous_ids: set[int] | None = None,
) -> dict:
    """Writes <name>.json and <name>.html into out_dir and returns the numbers; with the
    sense ids of the previous release, counts those this build no longer has."""
    numbers = _numbers(entries, apply, seed, previous_ids)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=2) + "\n", "utf-8")
    (out_dir / f"{name}.html").write_text(_html(numbers, entries), "utf-8")
    return numbers
