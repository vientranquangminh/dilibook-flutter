"""Synonyms and antonyms from Open English WordNet (WN-LMF XML)."""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

from .ids import entry_key

WN_POS = {"n": "noun", "v": "verb", "a": "adj", "s": "adj", "r": "adv"}
MAX_RELATIONS = 8


def _open(path: Path):
    return gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def load_relations(path: Path, keys: set[str]) -> dict[str, tuple[list[str], list[str]]]:
    """Returns (synonyms, antonyms) per requested entry key, at most 8 each."""
    sense_word: dict[str, tuple[str, str]] = {}
    key_senses: dict[str, list[tuple[str, str]]] = {}
    synset_words: dict[str, list[str]] = {}
    antonym_targets: dict[str, list[str]] = {}
    lemma: tuple[str, str] | None = None
    with _open(path) as stream:
        for event, element in ET.iterparse(stream, events=("start", "end")):
            tag = _local(element.tag)
            if event == "start":
                continue
            if tag == "Lemma":
                pos = WN_POS.get(element.get("partOfSpeech", ""))
                word = element.get("writtenForm", "")
                lemma = (word, pos) if pos else None
            elif tag == "Sense" and lemma:
                sense_id, synset = element.get("id"), element.get("synset")
                sense_word[sense_id] = lemma
                words = synset_words.setdefault(synset, [])
                if lemma[0] not in words:
                    words.append(lemma[0])
                key = entry_key(*lemma)
                if key in keys:
                    key_senses.setdefault(key, []).append((sense_id, synset))
                    for rel in element:
                        if _local(rel.tag) == "SenseRelation" and rel.get("relType") == "antonym":
                            antonym_targets.setdefault(sense_id, []).append(rel.get("target"))
            elif tag == "LexicalEntry":
                lemma = None
                element.clear()
            elif tag == "Synset":
                element.clear()

    out: dict[str, tuple[list[str], list[str]]] = {}
    for key, senses in key_senses.items():
        word = key.split("|", 1)[0]
        synonyms: list[str] = []
        antonyms: list[str] = []
        for sense_id, synset in senses:
            for other in synset_words.get(synset, ()):
                if other != word and other == other.lower() and other not in synonyms:
                    synonyms.append(other)
            for target in antonym_targets.get(sense_id, ()):
                other = sense_word.get(target, (None,))[0]
                if other and other != word and other not in antonyms:
                    antonyms.append(other)
        out[key] = (synonyms[:MAX_RELATIONS], antonyms[:MAX_RELATIONS])
    return out
