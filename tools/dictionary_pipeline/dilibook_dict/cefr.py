"""CEFR levels from the CEFR-J and Octanove vocabulary profiles."""

from __future__ import annotations

import csv
from pathlib import Path

from .ids import entry_key

CEFR_POS = {
    "noun": "noun",
    "verb": "verb",
    "be-verb": "verb",
    "do-verb": "verb",
    "have-verb": "verb",
    "modal auxiliary": "verb",
    "adjective": "adj",
    "adverb": "adv",
    "preposition": "prep",
    "pronoun": "pron",
    "conjunction": "conj",
    "determiner": "det",
    "interjection": "intj",
    "number": "num",
}
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def _read(path: Path, out: dict[str, str]) -> None:
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            pos = CEFR_POS.get((row.get("pos") or "").strip())
            level = (row.get("CEFR") or "").strip().upper()
            if pos is None or level not in LEVELS:
                continue
            for variant in (row.get("headword") or "").split("/"):
                word = variant.strip()
                if not word or (word != word.lower() and word != "I"):
                    continue
                out.setdefault(entry_key(word, pos), level)


def load_cefr(cefrj: Path, octanove: Path) -> dict[str, str]:
    """Returns CEFR levels keyed by entry key; CEFR-J wins over Octanove."""
    out: dict[str, str] = {}
    _read(cefrj, out)
    _read(octanove, out)
    return out
