"""Stable keys and ids derived from headwords and source glosses."""

from __future__ import annotations

import hashlib
import re

_SPACES = re.compile(r"\s+")
_TRAILING_PUNCT = re.compile(r"[\s.,;:!?]+$")


def entry_key(headword: str, pos: str) -> str:
    """Returns the entry key, e.g. "bank|noun"."""
    return f"{headword}|{pos}"


def normalise_gloss(gloss: str) -> str:
    """Lower-cases a gloss, collapses spaces and strips trailing punctuation."""
    text = _SPACES.sub(" ", gloss.strip().lower())
    return _TRAILING_PUNCT.sub("", text)


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def source_id(headword: str, pos: str, gloss: str) -> str:
    """Returns the 16-hex-char id of a source sense."""
    return _sha1(entry_key(headword, pos) + "\n" + normalise_gloss(gloss))[:16]


def int_id(text: str) -> int:
    """Returns a non-negative id below 2**60 derived from text."""
    return int(_sha1(text)[:15], 16)
