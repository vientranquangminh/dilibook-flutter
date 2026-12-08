"""Assignment of Vietnamese meanings to English senses."""

from __future__ import annotations

from .models import SourceSense

SINGLE_SENSE_GLOSSES = 2
MAX_GENERAL_GLOSSES = 4


def _unique(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        item = item.strip()
        if item and item not in out:
            out.append(item)
    return out


def _matches(gloss: str, translations: list[str]) -> bool:
    text = gloss.lower()
    return any(word.lower() in text for word in translations if word)


def assign_vi(senses: list[SourceSense], vi_glosses: list[str]) -> tuple[dict[str, str], str | None]:
    """Returns Vietnamese meanings per source_id and the leftover general meaning.

    A Vietnamese Wiktionary gloss that contains one of a sense's translation-table words is
    tied to that sense and preferred over the table; otherwise the table is used. When no
    sense has any such evidence, the first sense takes the first unused gloss, as both lists
    usually put the main sense first.
    """
    rest = _unique(vi_glosses)
    matched: dict[str, list[str]] = {}
    for gloss in list(rest):
        for sense in senses:
            if _matches(gloss, sense.vi_translations):
                matched.setdefault(sense.source_id, []).append(gloss)
                rest.remove(gloss)
                break
    meanings: dict[str, str] = {}
    for sense in senses:
        if sense.source_id in matched:
            meanings[sense.source_id] = "; ".join(matched[sense.source_id][:SINGLE_SENSE_GLOSSES])
            continue
        words = _unique(sense.vi_translations)
        if words:
            meanings[sense.source_id] = ", ".join(words)
    if len(senses) == 1 and senses[0].source_id not in meanings and rest:
        meanings[senses[0].source_id] = "; ".join(rest[:SINGLE_SENSE_GLOSSES])
        rest = rest[SINGLE_SENSE_GLOSSES:]
    elif senses and not meanings and rest:
        meanings[senses[0].source_id] = rest.pop(0)
    general = "; ".join(rest[:MAX_GENERAL_GLOSSES])
    return meanings, general or None
