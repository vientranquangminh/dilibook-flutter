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


def assign_vi(senses: list[SourceSense], vi_glosses: list[str]) -> tuple[dict[str, str], str | None]:
    """Returns Vietnamese meanings per source_id and the leftover general meaning."""
    meanings: dict[str, str] = {}
    for sense in senses:
        words = _unique(sense.vi_translations)
        if words:
            meanings[sense.source_id] = ", ".join(words)
    rest = _unique(vi_glosses)
    if len(senses) == 1 and senses[0].source_id not in meanings and rest:
        meanings[senses[0].source_id] = "; ".join(rest[:SINGLE_SENSE_GLOSSES])
        rest = rest[SINGLE_SENSE_GLOSSES:]
    general = "; ".join(rest[:MAX_GENERAL_GLOSSES])
    return meanings, general or None
