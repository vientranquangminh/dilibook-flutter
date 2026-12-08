"""Plain data types shared by the pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ExampleSource = Literal["wiktionary", "tatoeba", "generated"]
Tier = Literal["basic", "full"]


@dataclass(frozen=True)
class Example:
    """An example sentence with an optional Vietnamese translation."""

    text_en: str
    text_vi: str | None
    source: ExampleSource


@dataclass
class SourceSense:
    """One sense as read from English Wiktionary."""

    source_id: str
    gloss: str
    tags: tuple[str, ...]
    topics: tuple[str, ...]
    examples: list[Example] = field(default_factory=list)
    vi_translations: list[str] = field(default_factory=list)


@dataclass
class RawEntry:
    """One headword and part of speech as read from English Wiktionary."""

    headword: str
    pos: str
    senses: list[SourceSense]
    ipa_uk: str | None = None
    ipa_us: str | None = None
    forms: list[str] = field(default_factory=list)
    form_targets: list[str] = field(default_factory=list)
    satellites: set[str] = field(default_factory=set)


@dataclass
class Sense:
    """One sense as stored in the dictionary database."""

    id: int
    source_id: str
    ord: int
    guideword: str | None
    definition_en: str
    meaning_vi: str | None
    cefr: str | None
    reviewed: bool
    examples: list[Example] = field(default_factory=list)


@dataclass
class Entry:
    """One headword and part of speech as stored in the dictionary database."""

    id: int
    key: str
    headword: str
    pos: str
    ipa_uk: str | None
    ipa_us: str | None
    cefr: str | None
    freq_rank: int
    tier: Tier
    meaning_vi: str | None
    senses: list[Sense] = field(default_factory=list)
    forms: list[str] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)
    antonyms: list[str] = field(default_factory=list)
    tatoeba: list[Example] = field(default_factory=list)
