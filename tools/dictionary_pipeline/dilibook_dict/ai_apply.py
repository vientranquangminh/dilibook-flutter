"""Validation of AI chunk outputs and their application as the full tier."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

import jsonschema

from .chunks import load_schema
from .ids import int_id
from .models import Entry, Example, Sense

Kind = Literal["enriched", "reviewed"]


@dataclass
class ApplyResult:
    """Entries after applying AI outputs, with the count upgraded and what was rejected."""

    entries: list[Entry]
    upgraded: int = 0
    rejected: list[tuple[str, str]] = field(default_factory=list)


def _load(path: Path, kind: Kind) -> tuple[dict | None, list[str], dict[int, list[str]]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return None, [f"invalid JSON: {error}"], {}
    whole: list[str] = []
    per_item: dict[int, list[str]] = {}
    validator = jsonschema.Draft202012Validator(load_schema(kind))
    for error in validator.iter_errors(data):
        path_parts = list(error.absolute_path)
        if len(path_parts) >= 2 and path_parts[0] == "items" and isinstance(path_parts[1], int):
            per_item.setdefault(path_parts[1], []).append(error.message)
        else:
            whole.append(error.message)
    return data, whole, per_item


def validate_file(path: Path, kind: Kind) -> list[str]:
    """Returns the schema errors of an AI output file; empty when it is valid."""
    _, whole, per_item = _load(path, kind)
    return whole + [f"items[{i}]: {m}" for i, msgs in sorted(per_item.items()) for m in msgs]


def _chunk_sources(work_dir: Path) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for path in sorted((work_dir / "chunks").glob("*.json")):
        for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
            out[item["key"]] = {s["source_id"] for s in item["senses"]}
    return out


def _valid_items(work_dir: Path, kind: Kind, rejected: list[tuple[str, str]]) -> dict[str, dict]:
    items: dict[str, dict] = {}
    for path in sorted((work_dir / kind).glob("*.json")):
        label = f"{kind}/{path.name}"
        data, whole, per_item = _load(path, kind)
        if data is None or whole:
            rejected.append((label, "; ".join(whole)))
            continue
        for index, item in enumerate(data["items"]):
            key = item.get("key", label) if isinstance(item, dict) else label
            if index in per_item:
                rejected.append((key, f"{label}: " + "; ".join(per_item[index])))
                continue
            items[key] = item
    return items


def _full_entry(entry: Entry, item: dict, verdicts: dict[str, str]) -> Entry:
    senses = []
    for ord_, out in enumerate(item["senses"], start=1):
        example = out["example"]
        senses.append(
            Sense(
                id=int_id(out["source_id"]),
                source_id=out["source_id"],
                ord=ord_,
                guideword=out["guideword"],
                definition_en=out["definition_en"],
                meaning_vi=out["meaning_vi"],
                cefr=out["cefr"],
                reviewed=verdicts.get(out["source_id"]) == "ok",
                examples=[Example(example["en"], example["vi"], example["source"])],
            )
        )
    used = {x.text_en for s in senses for x in s.examples}
    tatoeba = [x for x in entry.tatoeba if x.text_en not in used]
    return replace(entry, tier="full", senses=senses, tatoeba=tatoeba)


def apply_ai(entries: list[Entry], work_dir: Path) -> ApplyResult:
    """Upgrades entries that have a valid enriched output; rejects broken ones per entry."""
    result = ApplyResult(entries=[])
    sources = _chunk_sources(work_dir)
    enriched = _valid_items(work_dir, "enriched", result.rejected)
    reviewed = _valid_items(work_dir, "reviewed", result.rejected)
    known = {e.key for e in entries}
    for key in sorted(set(enriched) - known):
        result.rejected.append((key, "unknown key"))

    for entry in entries:
        item = enriched.get(entry.key)
        if item is None:
            result.entries.append(entry)
            continue
        ids = [s["source_id"] for s in item["senses"]]
        allowed = sources.get(entry.key, {s.source_id for s in entry.senses})
        problem = None
        if any(i not in allowed for i in ids):
            problem = "unknown source_id"
        elif len(set(ids)) != len(ids):
            problem = "duplicate source_id"
        if problem:
            result.rejected.append((entry.key, problem))
            result.entries.append(entry)
            continue
        verdicts = {s["source_id"]: s["verdict"] for s in reviewed.get(entry.key, {}).get("senses", ())}
        result.entries.append(_full_entry(entry, item, verdicts))
        result.upgraded += 1
    return result
