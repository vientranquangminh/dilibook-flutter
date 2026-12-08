"""Parser for English entries of the Vietnamese Wiktionary (wiktextract JSONL)."""

from __future__ import annotations

import json
from pathlib import Path

from .filters import KEPT_POS
from .ids import entry_key
from .text import clean_gloss
from .wiktionary_en import open_text

VI_POS = {
    "Danh từ": "noun",
    "Động từ": "verb",
    "Tính từ": "adj",
    "Phó từ": "adv",
    "Trạng từ": "adv",
    "Giới từ": "prep",
    "Đại từ": "pron",
    "Liên từ": "conj",
    "Thán từ": "intj",
    "Mạo từ": "det",
    "Hạn định từ": "det",
    "Số từ": "num",
    "Cụm từ": "phrase",
}


def _pos(data: dict) -> str | None:
    title = (data.get("pos_title") or "").strip()
    if title in VI_POS:
        return VI_POS[title]
    pos = data.get("pos")
    return VI_POS.get(pos, pos if pos in KEPT_POS else None)


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def load_vi_glosses(path: Path) -> dict[str, list[str]]:
    """Returns cleaned Vietnamese glosses of English words keyed by entry key, in source order."""
    out: dict[str, list[str]] = {}
    with open_text(path) as lines:
        for line in lines:
            if not line.strip():
                continue
            data = json.loads(line)
            pos = _pos(data)
            if data.get("lang_code") != "en" or pos is None or not data.get("word"):
                continue
            bucket = out.setdefault(entry_key(data["word"], pos), [])
            for sense in data.get("senses", ()):
                glosses = sense.get("glosses") or ()
                gloss = clean_gloss(glosses[-1]) if glosses else None
                if gloss is None:
                    continue
                gloss = _lower_first(gloss)
                if gloss not in bucket:
                    bucket.append(gloss)
    return {key: value for key, value in out.items() if value}
