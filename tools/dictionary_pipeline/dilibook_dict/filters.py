"""Rules for which parts of speech and senses the dictionary keeps."""

from __future__ import annotations

import re

from .models import SourceSense

KEPT_POS = frozenset(
    {"noun", "verb", "adj", "adv", "prep", "pron", "conj", "intj", "det", "num", "phrase"}
)
DROP_TAGS = frozenset({"archaic", "obsolete", "rare", "dialectal"})
LETTER_NAME = re.compile(r"^the name of the .*\bletter\b", re.IGNORECASE)
FORM_TAGS = frozenset({"form-of", "alt-of", "no-gloss"})
NARROW_TOPICS = frozenset(
    {
        "alchemy", "astrology", "bookbinding", "cricket", "curling", "falconry", "fencing", "heraldry",
        "hurling", "lacrosse", "ninjutsu", "numismatics", "philately", "printing",
        "rugby", "shogi", "snooker", "typography", "weaving",
    }
)


def keep_sense(sense: SourceSense) -> bool:
    """Returns whether a source sense belongs in a learner's dictionary."""
    tags = set(sense.tags)
    if tags & DROP_TAGS or tags & FORM_TAGS:
        return False
    if LETTER_NAME.match(sense.gloss):
        return False
    if sense.topics and all(topic in NARROW_TOPICS for topic in sense.topics):
        return False
    return True
