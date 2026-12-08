"""The open sources the dictionary is built from, and their downloader."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

_CHUNK = 1 << 20
_USER_AGENT = "dilibook-dictionary-pipeline/0.1"


@dataclass(frozen=True)
class SourceSpec:
    """Where a source is downloaded from and how it is licensed."""

    name: str
    url: str
    filename: str
    licence: str
    attribution: str


@dataclass(frozen=True)
class SourceRecord:
    """What was downloaded for a source, recorded in cache/sources.json."""

    name: str
    url: str
    file: str
    sha256: str
    bytes: int
    downloaded_at: str
    licence: str
    attribution: str


SOURCES: dict[str, SourceSpec] = {
    "wiktionary_en": SourceSpec(
        name="English Wiktionary (wiktextract, kaikki.org)",
        url="https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl",
        filename="kaikki.org-dictionary-English.jsonl",
        licence="CC BY-SA 4.0 and GFDL",
        attribution="Wiktionary contributors; extracted by Tatu Ylonen's wiktextract (kaikki.org)",
    ),
    "wiktionary_vi": SourceSpec(
        name="Vietnamese Wiktionary (wiktextract, kaikki.org)",
        url="https://kaikki.org/viwiktionary/raw-wiktextract-data.jsonl.gz",
        filename="viwiktionary-raw-wiktextract-data.jsonl.gz",
        licence="CC BY-SA 4.0 and GFDL",
        attribution="Wiktionary tiếng Việt contributors; extracted by wiktextract (kaikki.org)",
    ),
    "wordnet": SourceSpec(
        name="Open English WordNet 2025",
        url="https://github.com/globalwordnet/english-wordnet/releases/download/2025-edition/english-wordnet-2025.xml.gz",
        filename="english-wordnet-2025.xml.gz",
        licence="CC BY 4.0",
        attribution="Open English WordNet (McCrae et al.), en-word.net",
    ),
    "cefrj": SourceSpec(
        name="CEFR-J Vocabulary Profile 1.5",
        url="https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/cefrj-vocabulary-profile-1.5.csv",
        filename="cefrj-vocabulary-profile-1.5.csv",
        licence="Free for research and commercial use with citation",
        attribution="CEFR-J Wordlist Version 1.5, compiled by Yukio Tono, Tokyo University of Foreign Studies",
    ),
    "octanove": SourceSpec(
        name="Octanove Vocabulary Profile C1/C2 1.0",
        url="https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/octanove-vocabulary-profile-c1c2-1.0.csv",
        filename="octanove-vocabulary-profile-c1c2-1.0.csv",
        licence="CC BY-SA 4.0",
        attribution="Octanove Vocabulary Profile, Octanove Labs",
    ),
    "tatoeba_pairs": SourceSpec(
        name="Tatoeba English–Vietnamese sentence pairs",
        url="https://www.manythings.org/anki/vie-eng.zip",
        filename="vie-eng.zip",
        licence="CC BY 2.0 FR",
        attribution="Tatoeba contributors (tatoeba.org); pairs compiled by manythings.org",
    ),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(_CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_records(path: Path) -> dict[str, SourceRecord]:
    if not path.exists():
        return {}
    return {k: SourceRecord(**v) for k, v in json.loads(path.read_text("utf-8")).items()}


def _fetch_to(url: str, target: Path, fetch: Callable) -> None:
    part = target.with_name(target.name + ".part")
    try:
        with fetch(Request(url, headers={"User-Agent": _USER_AGENT})) as response:
            expected = response.headers.get("Content-Length")
            written = 0
            with part.open("wb") as out:
                for block in iter(lambda: response.read(_CHUNK), b""):
                    out.write(block)
                    written += len(block)
        if expected is not None and written != int(expected):
            raise IOError(f"{url}: got {written} of {expected} bytes")
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def download_all(
    cache_dir: Path,
    sources: dict[str, SourceSpec] = SOURCES,
    fetch: Callable = urlopen,
) -> dict[str, SourceRecord]:
    """Downloads every source not yet in the cache and writes cache/sources.json."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    index = cache_dir / "sources.json"
    records = _load_records(index)
    for key, spec in sources.items():
        target = cache_dir / spec.filename
        old = records.get(key)
        if old and old.url == spec.url and target.exists() and target.stat().st_size == old.bytes:
            continue
        _fetch_to(spec.url, target, fetch)
        records[key] = SourceRecord(
            name=spec.name,
            url=spec.url,
            file=spec.filename,
            sha256=_sha256(target),
            bytes=target.stat().st_size,
            downloaded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            licence=spec.licence,
            attribution=spec.attribution,
        )
        index.write_text(
            json.dumps({k: asdict(v) for k, v in sorted(records.items())}, indent=2, ensure_ascii=False) + "\n",
            "utf-8",
        )
    return {key: records[key] for key in sources}
