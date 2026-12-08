"""Chunk files that carry trimmed entries to the AI enrichment runs."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Entry, RawEntry

CHUNK_MAX_SENSES = 8
CHUNK_MAX_EXAMPLES = 2
SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
_CHUNK_NAME = re.compile(r"^(\d{4})\.json$")


def load_schema(name: str) -> dict:
    """Returns the JSON schema named "enriched" or "reviewed"."""
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def _unique(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


def _item(entry: Entry, raw: RawEntry | None) -> dict:
    basic = {s.source_id: s for s in entry.senses}
    sources = raw.senses[:CHUNK_MAX_SENSES] if raw else []
    senses = []
    for source in sources:
        placed = basic.get(source.source_id)
        candidates = list(source.vi_translations)
        if placed and placed.meaning_vi:
            candidates.append(placed.meaning_vi)
        senses.append(
            {
                "source_id": source.source_id,
                "gloss": source.gloss,
                "tags": list(source.tags),
                "examples": [x.text_en for x in source.examples[:CHUNK_MAX_EXAMPLES]],
                "vi_candidates": _unique(candidates),
            }
        )
    pairs = list(entry.tatoeba) + [x for s in entry.senses for x in s.examples if x.source == "tatoeba"]
    return {
        "key": entry.key,
        "headword": entry.headword,
        "pos": entry.pos,
        "cefr": entry.cefr,
        "senses": senses,
        "vi_general": entry.meaning_vi,
        "tatoeba": [{"en": x.text_en, "vi": x.text_vi} for x in pairs],
    }


def chunk_keys(chunks_dir: Path) -> tuple[set[str], int]:
    """Returns the keys already in chunk files and the highest chunk number."""
    keys: set[str] = set()
    highest = 0
    if chunks_dir.exists():
        for path in chunks_dir.iterdir():
            match = _CHUNK_NAME.match(path.name)
            if not match:
                continue
            highest = max(highest, int(match.group(1)))
            keys.update(i["key"] for i in json.loads(path.read_text(encoding="utf-8"))["items"])
    return keys, highest


def write_new_chunks(entries: list[Entry], raw: dict[str, RawEntry], work_dir: Path, size: int = 50) -> list[Path]:
    """Writes chunks of `size` headwords for entries not yet in any chunk; never touches old chunks."""
    chunks_dir = work_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    done, number = chunk_keys(chunks_dir)
    groups: dict[str, list[Entry]] = {}
    for entry in entries:
        if entry.key not in done:
            groups.setdefault(entry.headword, []).append(entry)
    headwords = list(groups)
    written: list[Path] = []
    for start in range(0, len(headwords), size):
        number += 1
        name = f"{number:04d}"
        items = [_item(e, raw.get(e.key)) for word in headwords[start:start + size] for e in groups[word]]
        path = chunks_dir / f"{name}.json"
        path.write_text(json.dumps({"chunk": name, "items": items}, ensure_ascii=False, indent=1) + "\n", "utf-8")
        written.append(path)
    return written
