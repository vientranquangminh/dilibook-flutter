"""Streaming parser for the kaikki.org English Wiktionary JSONL."""

from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass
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
TARGET_SKIPPED_TAGS = frozenset({"archaic", "obsolete", "rare", "dialectal", "nonstandard", "misspelling"})
PLURAL_TAGS = frozenset({"plural", "plural-only"})
DEMOTED_TAGS = frozenset({"vulgar", "offensive", "derogatory", "slur"})
MAJOR_ETYMOLOGY_SHARE = 0.25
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


@dataclass
class _Line:
    entry: RawEntry
    weight: int
    etymology: object
    is_form: bool


def _targets(raw: dict) -> list[str]:
    tags = set(raw.get("tags", ()))
    if not tags & INFLECTION_TAGS or tags & TARGET_SKIPPED_TAGS:
        return []
    return [w.strip() for t in raw.get("form_of") or () for w in (t.get("word") or "").split(" and ") if w.strip()]


def _parse(data: dict) -> tuple[RawEntry, list[dict]]:
    word, pos = data["word"], data["pos"]
    senses: list[SourceSense] = []
    translations: list[dict] = list(data.get("translations", ()))
    targets: list[str] = []
    seen: set[str] = set()
    for raw in data.get("senses", ()):
        targets.extend(t for t in _targets(raw) if t != word and t not in targets)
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
    uk, us = _ipa(data.get("sounds", ()))
    entry = RawEntry(word, pos, senses, uk, us, _forms(word, data.get("forms", ())), targets)
    if targets:
        entry.satellites = {s.source_id for s in senses}
    return entry, translations


def _order(lines: list[_Line]) -> list[SourceSense]:
    """Interleaves the senses of the major etymologies (by translation count), then appends
    the minor ones, then moves vulgar and offensive senses to the end."""
    top = max(line.weight for line in lines)
    ranked = sorted(lines, key=lambda line: -line.weight)
    major = [line for line in ranked if line.weight >= top * MAJOR_ETYMOLOGY_SHARE]
    minor = [line for line in ranked if line.weight < top * MAJOR_ETYMOLOGY_SHARE]
    senses: list[SourceSense] = []
    seen: set[str] = set()

    def add(sense: SourceSense) -> None:
        if sense.source_id not in seen:
            seen.add(sense.source_id)
            senses.append(sense)

    for i in range(max(len(line.entry.senses) for line in major)):
        for line in major:
            if i < len(line.entry.senses):
                add(line.entry.senses[i])
    for line in minor:
        for sense in line.entry.senses:
            add(sense)
    return sorted(senses, key=lambda s: bool(set(s.tags) & DEMOTED_TAGS))


def _combine(lines: list[_Line]) -> RawEntry:
    """Merges the lines of one word and pos; senses that only qualify an inflected form
    (on its line, or plural-only in its etymology) are marked as satellites."""
    first = lines[0].entry
    form_etymologies = {line.etymology for line in lines if line.is_form}
    satellites: set[str] = set()
    targets: list[str] = []
    forms: list[str] = []
    for line in lines:
        satellites |= line.entry.satellites
        targets.extend(t for t in line.entry.form_targets if t not in targets)
        forms.extend(f for f in line.entry.forms if f not in forms)
        if line.etymology in form_etymologies:
            satellites |= {s.source_id for s in line.entry.senses if set(s.tags) & PLURAL_TAGS}
    return RawEntry(
        headword=first.headword,
        pos=first.pos,
        senses=_order(lines),
        ipa_uk=next((line.entry.ipa_uk for line in lines if line.entry.ipa_uk), None),
        ipa_us=next((line.entry.ipa_us for line in lines if line.entry.ipa_us), None),
        forms=forms,
        form_targets=targets,
        satellites=satellites,
    )


def iter_raw_entries(path: Path) -> Iterator[RawEntry]:
    """Yields English entries of kept parts of speech, merging the lines of one word per pos.

    Kaikki writes all lines of one word together, but its parts of speech interleave by
    etymology (noun, verb, noun), so lines are grouped per word and merged per pos.
    """
    word: str | None = None
    group: dict[str, list[_Line]] = {}
    with open_text(path) as lines:
        for line in lines:
            if not line.strip():
                continue
            data = json.loads(line)
            if data.get("lang_code") != "en":
                continue
            word_text, pos = data.get("word", ""), data.get("pos")
            if pos == "name" and word_text == word_text.lower():
                continue
            pos = POS_ALIASES.get(pos, pos)
            if pos not in KEPT_POS:
                continue
            data["pos"] = pos
            entry, translations = _parse(data)
            _attach_translations(entry.senses, translations)
            if entry.headword != word:
                yield from (_combine(parts) for parts in group.values())
                word, group = entry.headword, {}
            item = _Line(entry, len(translations), data.get("etymology_number"), bool(entry.form_targets))
            group.setdefault(pos, []).append(item)
    yield from (_combine(parts) for parts in group.values())
