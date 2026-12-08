"""Selection of the dictionary's headwords by frequency and CEFR level."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

from .frequency import rank_for_zipf, rank_of, zipf
from .ids import entry_key
from .models import RawEntry

PHRASAL_VERB_MAX_RANK = 3000
PARTICLES = frozenset(
    "up down out off on in away back over through around round along after into about across by forward".split()
)


@dataclass
class Selection:
    """The selected entries, their inflected forms and their frequency ranks."""

    entries: list[RawEntry] = field(default_factory=list)
    forms: dict[str, str] = field(default_factory=dict)
    ranks: dict[str, int] = field(default_factory=dict)


def is_headword_candidate(entry: RawEntry, capitalised: frozenset[str] = frozenset()) -> bool:
    """Returns whether an entry may become a headword: a lemma with senses that is lower-case,
    "I", or a capitalised word from the CEFR lists (months, days, DVD)."""
    word = entry.headword
    if entry.form_of or not entry.senses:
        return False
    return word == "I" or word == word.lower() or word in capitalised


def _word_rank(word: str, forms: Iterable[str]) -> int | None:
    ranks = [r for r in (rank_of(w) for w in (word, *forms)) if r is not None]
    return min(ranks) if ranks else None


def is_phrasal_verb(word: str, pos: str) -> bool:
    """Returns whether a phrase is a common verb + particle, e.g. "give up"."""
    tokens = word.split()
    if pos != "verb" or len(tokens) != 2 or tokens[1] not in PARTICLES:
        return False
    rank = rank_of(tokens[0])
    return rank is not None and rank <= PHRASAL_VERB_MAX_RANK


def _stream(entries: Iterable[RawEntry] | Callable[[], Iterable[RawEntry]]) -> Callable[[], Iterable[RawEntry]]:
    if callable(entries):
        return entries
    materialised = list(entries)
    return lambda: materialised


def select_headwords(
    entries: Iterable[RawEntry] | Callable[[], Iterable[RawEntry]],
    cefr: dict[str, str],
    limit: int = 30_000,
    include_all_cefr: bool = True,
) -> Selection:
    """Picks the top `limit` headwords by frequency plus (by default) every CEFR word, in two passes."""
    stream = _stream(entries)
    lemma_forms: dict[str, list[str]] = {}
    form_links: dict[str, str] = {}
    cefr_words = {key.split("|", 1)[0] for key in cefr}
    phrase_pos: dict[str, set[str]] = {}
    capitalised = frozenset(w for w in cefr_words if w != w.lower())
    for entry in stream():
        if entry.form_of and entry.headword != entry.form_of:
            form_links.setdefault(entry.headword, entry.form_of)
        if is_headword_candidate(entry, capitalised):
            if " " in entry.headword:
                phrase_pos.setdefault(entry.headword, set()).add(entry.pos)
            bucket = lemma_forms.setdefault(entry.headword, [])
            bucket.extend(f for f in entry.forms if f not in bucket)

    confirmed: dict[str, list[str]] = {}
    for form, lemma in form_links.items():
        if lemma in lemma_forms and form == form.lower() and form not in lemma_forms:
            confirmed.setdefault(lemma, []).append(form)
            if form not in lemma_forms[lemma]:
                lemma_forms[lemma].append(form)

    ranked: dict[str, int] = {}
    for word in lemma_forms:
        if " " in word:
            continue
        rank = _word_rank(word, confirmed.get(word, ()))
        if rank is not None:
            ranked[word] = rank
    top = sorted(ranked, key=lambda w: (ranked[w], w))[:limit]
    chosen = set(top)
    if include_all_cefr:
        chosen |= cefr_words & lemma_forms.keys()
    for word, kinds in phrase_pos.items():
        if not (word in cefr_words or any(is_phrasal_verb(word, p) for p in kinds)):
            continue
        if not include_all_cefr and not all(t in chosen for t in word.split()):
            continue
        chosen.add(word)
    for word in chosen - ranked.keys():
        ranked[word] = rank_for_zipf(zipf(word))

    selection = Selection()
    for entry in stream():
        if entry.headword in chosen and is_headword_candidate(entry, capitalised):
            selection.entries.append(entry)
            selection.ranks[entry_key(entry.headword, entry.pos)] = ranked[entry.headword]
    selection.entries.sort(key=lambda e: (selection.ranks[entry_key(e.headword, e.pos)], e.headword, e.pos))

    for word in sorted(chosen, key=lambda w: (ranked[w], w)):
        for form in lemma_forms[word]:
            if form not in chosen:
                selection.forms.setdefault(form, word)
    return selection
