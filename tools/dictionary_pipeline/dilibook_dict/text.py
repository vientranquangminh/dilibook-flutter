"""Cleaning of wiki markup left in glosses."""

from __future__ import annotations

import re

_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]")
_SPACES = re.compile(r"\s+")
_TRAILING = re.compile(r"[\s.;:,]+$")
_DROPPED = re.compile(
    r"^(alternative (form|spelling|letter-case form) of|obsolete (form|spelling) of|"
    r"archaic (form|spelling) of|misspelling of|nonstandard (form|spelling) of|see\s|"
    r"an? (surname|((male|female|unisex) )?given name|placename|place name)\b)",
    re.IGNORECASE,
)


def clean_gloss(text: str) -> str | None:
    """Strips wiki markup and trailing punctuation; returns None for empty or pointer glosses."""
    previous = None
    while previous != text:
        previous, text = text, _TEMPLATE.sub("", text)
    text = _LINK.sub(r"\1", text)
    text = text.replace("'''", "").replace("''", "")
    text = _TRAILING.sub("", _SPACES.sub(" ", text).strip())
    if not text or _DROPPED.match(text):
        return None
    return text
