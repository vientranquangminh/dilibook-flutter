"""English–Vietnamese example pairs from the Tatoeba export."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Iterator

from .models import Example

MAX_WORDS = 12
MAX_PAIRS = 3
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")


def _lines(path: Path) -> Iterator[str]:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            name = next(n for n in archive.namelist() if n.endswith(".txt") and not n.startswith("_"))
            with archive.open(name) as raw:
                yield from io.TextIOWrapper(raw, encoding="utf-8")
        return
    with path.open(encoding="utf-8") as f:
        yield from f


def _headword(token: str, forms: dict[str, list[str]], headwords: set[str]) -> str | None:
    if token == "i" and "I" in headwords:
        return "I"
    if token in headwords:
        return token
    return next((lemma for lemma in forms.get(token, ()) if lemma in headwords), None)


def load_pairs(path: Path, forms: dict[str, list[str]], headwords: set[str]) -> dict[str, list[Example]]:
    """Returns up to 3 short EN–VI pairs per headword, shortest first."""
    found: dict[str, list[tuple[int, int, str, str]]] = {}
    for line in _lines(path):
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 2:
            continue
        en, vi = parts[0].strip(), parts[1].strip()
        tokens = _WORD.findall(en.lower())
        if not en or not vi or not tokens or len(en.split()) > MAX_WORDS:
            continue
        rank = (len(en.split()), len(en), en, vi)
        for word in {h for t in tokens if (h := _headword(t, forms, headwords))}:
            bucket = found.setdefault(word, [])
            if any(item[2] == en for item in bucket):
                continue
            bucket.append(rank)
            bucket.sort()
            del bucket[MAX_PAIRS:]
    return {
        word: [Example(text_en=en, text_vi=vi, source="tatoeba") for _, _, en, vi in bucket]
        for word, bucket in found.items()
    }
