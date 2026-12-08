"""Selection of the dictionary's headwords by frequency and CEFR level."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Iterable

from .frequency import rank_for_zipf, rank_of, zipf
from .ids import entry_key
from .models import RawEntry

PHRASAL_VERB_MAX_RANK = 3000
TOP_RANK_NONE = 10**9
AUXILIARIES = frozenset("be have do will would can could shall should may might must".split())
PARTICLES = frozenset(
    "up down out off on in away back over through around round along after into about across by forward".split()
)


@dataclass
class Selection:
    """The selected entries, their inflected forms and their frequency ranks."""

    entries: list[RawEntry] = field(default_factory=list)
    forms: dict[str, list[str]] = field(default_factory=dict)
    ranks: dict[str, int] = field(default_factory=dict)


def is_headword_candidate(entry: RawEntry, capitalised: frozenset[str] = frozenset()) -> bool:
    """Returns whether an entry may become a headword: it has senses and is lower-case, "I", or
    a capitalised word from the CEFR lists (months, days, DVD)."""
    word = entry.headword
    if not entry.senses:
        return False
    return word == "I" or word == word.lower() or word in capitalised


def _word_rank(word: str, forms: Iterable[str]) -> int | None:
    if len(word) == 1 and word not in ("a", "I"):
        return None
    ranks = [r for r in (rank_of(w) for w in (word, *forms)) if r is not None]
    return min(ranks) if ranks else None


def is_phrasal_verb(word: str, pos: str) -> bool:
    """Returns whether a phrase is a common verb + particle, e.g. "give up"."""
    tokens = word.split()
    if pos != "verb" or len(tokens) != 2 or tokens[1] not in PARTICLES or tokens[0] in AUXILIARIES:
        return False
    rank = rank_of(tokens[0])
    return rank is not None and rank <= PHRASAL_VERB_MAX_RANK


def _stream(entries: Iterable[RawEntry] | Callable[[], Iterable[RawEntry]]) -> Callable[[], Iterable[RawEntry]]:
    if callable(entries):
        return entries
    materialised = list(entries)
    return lambda: materialised


def _lemma_senses(entry: RawEntry) -> list:
    return [s for s in entry.senses if s.source_id not in entry.satellites]


def select_headwords(
    entries: Iterable[RawEntry] | Callable[[], Iterable[RawEntry]],
    cefr: dict[str, str],
    limit: int = 30_000,
    include_all_cefr: bool = True,
) -> Selection:
    """Picks the top `limit` headwords by frequency plus (by default) every CEFR word, in two passes.

    An inflected form (`boys`, `went`) is a headword only when it is in the CEFR lists or has
    senses of its own beyond those that qualify the form; either way it links to its lemmas.
    """
    stream = _stream(entries)
    cefr_words = {key.split("|", 1)[0] for key in cefr}
    capitalised = frozenset(w for w in cefr_words if w != w.lower())
    targets: dict[str, list[str]] = {}
    candidates: dict[str, list[tuple[str, list[str], bool]]] = {}
    for entry in stream():
        word = entry.headword
        if entry.form_targets and word == word.lower():
            bucket = targets.setdefault(word, [])
            bucket.extend(t for t in entry.form_targets if t not in bucket)
        if is_headword_candidate(entry, capitalised):
            is_form = (
                bool(entry.form_targets)
                and not _lemma_senses(entry)
                and entry_key(word, entry.pos) not in cefr
            )
            candidates.setdefault(word, []).append((entry.pos, list(entry.forms), is_form))

    form_keys: set[tuple[str, str]] = set()
    lemma_forms: dict[str, list[str]] = {}
    phrase_pos: dict[str, set[str]] = {}
    for word, items in candidates.items():
        for pos, forms, is_form in items:
            if is_form and any(t in candidates for t in targets.get(word, ())):
                form_keys.add((word, pos))
                continue
            bucket = lemma_forms.setdefault(word, [])
            bucket.extend(f for f in forms if f not in bucket)
            if " " in word:
                phrase_pos.setdefault(word, set()).add(pos)

    links: dict[str, list[str]] = {}
    for form, options in targets.items():
        known = [t for t in options if t in lemma_forms]
        if known:
            links[form] = sorted(known, key=lambda t: (rank_of(t) or TOP_RANK_NONE, known.index(t)))

    confirmed: dict[str, list[str]] = {}
    for form, lemmas in links.items():
        if form not in lemma_forms:
            confirmed.setdefault(lemmas[0], []).append(form)
            if form not in lemma_forms[lemmas[0]]:
                lemma_forms[lemmas[0]].append(form)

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
        key = entry_key(entry.headword, entry.pos)
        if (
            entry.headword in chosen
            and is_headword_candidate(entry, capitalised)
            and (entry.headword, entry.pos) not in form_keys
        ):
            if entry.satellites and key not in cefr and _lemma_senses(entry):
                entry = replace(entry, senses=_lemma_senses(entry))
            selection.entries.append(entry)
            selection.ranks[key] = ranked[entry.headword]
    selection.entries.sort(key=lambda e: (selection.ranks[entry_key(e.headword, e.pos)], e.headword, e.pos))

    for form, lemmas in sorted(links.items()):
        kept = [lemma for lemma in lemmas if lemma in chosen]
        if kept:
            selection.forms[form] = kept
    linked = set(selection.forms)
    for word in sorted(chosen, key=lambda w: (ranked[w], w)):
        for form in lemma_forms[word]:
            if form in chosen or form in linked:
                continue
            if word not in selection.forms.setdefault(form, []):
                selection.forms[form].append(word)
    return selection
