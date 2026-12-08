"""Streaming parser for the kaikki.org English Wiktionary JSONL."""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import IO, Iterator

from .filters import KEPT_POS, keep_sense
from .ids import source_id
from .models import Example, RawEntry, SourceSense
from .text import clean_gloss

UK_TAGS = frozenset({"Received-Pronunciation", "UK", "British"})
US_TAGS = frozenset({"General-American", "US", "American"})
SKIPPED_FORM_TAGS = frozenset(
    {
        "inflection-template", "table-tags", "class", "romanization", "canonical", "alternative",
        "obsolete", "archaic", "dated", "rare", "misspelling", "pronunciation-spelling",
        "nonstandard", "dialectal",
    }
)
INFLECTION_TAGS = frozenset(
    {"plural", "past", "participle", "present", "third-person", "comparative", "superlative", "gerund"}
)
MATCH_THRESHOLD = 0.5
POS_ALIASES = {"article": "det", "prep_phrase": "phrase", "postp": "adv", "name": "noun"}
_WORD = re.compile(r"[a-z]+")
_STOPWORDS = frozenset(
    "a an the of or and to in on at for by with from as is be that which who one some any "
    "other such its it this these those etc".split()
)


def open_text(path: Path) -> IO[str]:
    """Opens a text file, transparently gunzipping .gz files."""
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open(encoding="utf-8")


def content_words(text: str) -> set[str]:
    """Returns the lower-case content words of a text."""
    return {w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS}


def containment(hint: set[str], words: set[str]) -> float:
    """Returns the share of a translation's sense-label words found in a gloss."""
    return len(hint & words) / len(hint) if hint and words else 0.0


def _ipa(sounds: list[dict]) -> tuple[str | None, str | None]:
    uk = us = plain = None
    for sound in sounds:
        ipa = sound.get("ipa")
        if not ipa:
            continue
        tags = set(sound.get("tags", ()))
        if tags & UK_TAGS and uk is None:
            uk = ipa
        elif tags & US_TAGS and us is None:
            us = ipa
        elif not tags and plain is None:
            plain = ipa
    return uk or plain, us or plain


def _forms(word: str, forms: list[dict]) -> list[str]:
    out: list[str] = []
    for item in forms:
        form = item.get("form", "").strip()
        if not form or form == word or form in out or " " in form or not any(c.isalpha() for c in form):
            continue
        tags = set(item.get("tags", ()))
        if tags & SKIPPED_FORM_TAGS or not tags & INFLECTION_TAGS or tags & {"abbreviation", "initialism"}:
            continue
        out.append(form)
    return out


def _examples(raw: list[dict]) -> list[Example]:
    out = []
    for item in raw:
        text = (item.get("text") or "").strip()
        if text and item.get("type", "example") == "example":
            out.append(Example(text_en=text, text_vi=None, source="wiktionary"))
    return out


def _attach_translations(senses: list[SourceSense], translations: list[dict]) -> None:
    """Places each Vietnamese translation on the sense whose gloss best contains its sense
    label (earliest sense on ties); otherwise on the sense Wiktionary put it under, or the first."""
    if not senses:
        return
    by_id = {s.source_id: s for s in senses}
    words = [content_words(s.gloss) for s in senses]
    for item in translations:
        word = (item.get("word") or "").strip()
        if item.get("code") != "vi" or not word:
            continue
        hint = content_words(item.get("sense") or "")
        scores = [containment(hint, w) for w in words]
        best = max(range(len(senses)), key=lambda i: (scores[i], -i))
        if scores[best] >= MATCH_THRESHOLD:
            target = senses[best]
        else:
            target = by_id.get(item.get("_orig"), senses[0])
        if word not in target.vi_translations:
            target.vi_translations.append(word)


def _parse(data: dict) -> tuple[RawEntry, list[dict]]:
    word, pos = data["word"], data["pos"]
    senses: list[SourceSense] = []
    translations: list[dict] = list(data.get("translations", ()))
    target_of = None
    seen: set[str] = set()
    for raw in data.get("senses", ()):
        targets = raw.get("form_of") or raw.get("alt_of") or ()
        if targets and target_of is None:
            target_of = targets[0].get("word")
        glosses = raw.get("glosses") or ()
        gloss = clean_gloss(glosses[-1]) if glosses else None
        if gloss is None:
            continue
        sense = SourceSense(
            source_id=source_id(word, pos, gloss),
            gloss=gloss,
            tags=tuple(raw.get("tags", ())),
            topics=tuple(raw.get("topics", ())),
            examples=_examples(raw.get("examples", ())),
        )
        if sense.source_id in seen or not keep_sense(sense):
            continue
        seen.add(sense.source_id)
        senses.append(sense)
        translations.extend({**t, "_orig": sense.source_id} for t in raw.get("translations", ()))
    form_of = None if senses else target_of
    uk, us = _ipa(data.get("sounds", ()))
    entry = RawEntry(word, pos, senses, uk, us, _forms(word, data.get("forms", ())), form_of)
    return entry, translations


def _combine(parts: list[RawEntry]) -> RawEntry:
    """Merges the lines of one word and pos, interleaving their senses so each etymology
    keeps its first senses under the sense caps."""
    first = parts[0]
    senses: list[SourceSense] = []
    seen: set[str] = set()
    for i in range(max(len(p.senses) for p in parts)):
        for part in parts:
            if i < len(part.senses) and part.senses[i].source_id not in seen:
                seen.add(part.senses[i].source_id)
                senses.append(part.senses[i])
    forms: list[str] = []
    for part in parts:
        forms.extend(f for f in part.forms if f not in forms)
    return RawEntry(
        headword=first.headword,
        pos=first.pos,
        senses=senses,
        ipa_uk=next((p.ipa_uk for p in parts if p.ipa_uk), None),
        ipa_us=next((p.ipa_us for p in parts if p.ipa_us), None),
        forms=forms,
        form_of=None if any(p.senses and not p.form_of for p in parts)
        else next((p.form_of for p in parts if p.form_of), None),
    )


def iter_raw_entries(path: Path) -> Iterator[RawEntry]:
    """Yields English entries of kept parts of speech, merging the lines of one word per pos.

    Kaikki writes all lines of one word together, but its parts of speech interleave by
    etymology (noun, verb, noun), so lines are grouped per word and merged per pos.
    """
    word: str | None = None
    group: dict[str, list[RawEntry]] = {}
    with open_text(path) as lines:
        for line in lines:
            if not line.strip():
                continue
            data = json.loads(line)
            if data.get("lang_code") != "en":
                continue
            pos = POS_ALIASES.get(data.get("pos"), data.get("pos"))
            if pos not in KEPT_POS:
                continue
            data["pos"] = pos
            entry, translations = _parse(data)
            _attach_translations(entry.senses, translations)
            if entry.headword != word:
                yield from (_combine(parts) for parts in group.values())
                word, group = entry.headword, {}
            group.setdefault(pos, []).append(entry)
    yield from (_combine(parts) for parts in group.values())
