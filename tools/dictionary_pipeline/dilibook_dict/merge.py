"""Merging of all sources into basic-tier dictionary entries."""

from __future__ import annotations

from collections import Counter

from .ids import entry_key, int_id
from .models import Entry, Example, Sense
from .select import Selection
from .vi_match import assign_vi

BASIC_MAX_SENSES = 4


def merge_basic(
    selection: Selection,
    vi: dict[str, list[str]],
    cefr: dict[str, str],
    relations: dict[str, tuple[list[str], list[str]]],
    pairs: dict[str, list[Example]],
) -> list[Entry]:
    """Builds basic-tier entries sorted by (freq_rank, headword, pos)."""
    forms_of: dict[str, list[str]] = {}
    for form, lemmas in selection.forms.items():
        for lemma in lemmas:
            forms_of.setdefault(lemma, []).append(form)
    pos_count = Counter(raw.headword for raw in selection.entries)

    entries: list[Entry] = []
    for raw in selection.entries:
        key = entry_key(raw.headword, raw.pos)
        proper = raw.headword != raw.headword.lower() and raw.headword != "I"
        kept = raw.senses[: 1 if proper else BASIC_MAX_SENSES]
        meanings, general = assign_vi(kept, vi.get(key, []))
        word_pairs = list(pairs.get(raw.headword, []))
        place_pair = len(kept) == 1 and pos_count[raw.headword] == 1
        senses: list[Sense] = []
        for ord_, source in enumerate(kept, start=1):
            examples = source.examples[:1]
            if not examples and place_pair and word_pairs:
                examples = [word_pairs.pop(0)]
            senses.append(
                Sense(
                    id=int_id(source.source_id),
                    source_id=source.source_id,
                    ord=ord_,
                    guideword=None,
                    definition_en=source.gloss,
                    meaning_vi=meanings.get(source.source_id),
                    cefr=None,
                    reviewed=False,
                    examples=examples,
                )
            )
        synonyms, antonyms = relations.get(key, ([], []))
        entries.append(
            Entry(
                id=int_id(key),
                key=key,
                headword=raw.headword,
                pos=raw.pos,
                ipa_uk=raw.ipa_uk,
                ipa_us=raw.ipa_us,
                cefr=cefr.get(key),
                freq_rank=selection.ranks[key],
                tier="basic",
                meaning_vi=general,
                senses=senses,
                forms=list(forms_of.get(raw.headword, [])),
                synonyms=list(synonyms),
                antonyms=list(antonyms),
                tatoeba=word_pairs,
            )
        )
    entries.sort(key=lambda e: (e.freq_rank, e.headword, e.pos))
    return entries
