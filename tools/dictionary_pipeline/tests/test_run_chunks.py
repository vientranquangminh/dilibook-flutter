import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "run_chunks.sh"
SID = "0123456789abcdef"

STUB = r'''
import json, os, sys
tool, step, chunk = sys.argv[1:4]
work = os.environ["DILIBOOK_WORK_DIR"]
mode = os.environ.get("STUB_MODE", "ok")
with open(os.path.join(work, "calls.log"), "a") as log:
    log.write(f"{tool} {step} {chunk}\n")
if mode == "fail":
    sys.exit(1)
out = "enriched" if step == "enrich" else "reviewed"
if step == "enrich":
    sense = {"source_id": "0123456789abcdef", "guideword": "g", "definition_en": "a definition",
             "meaning_vi": "nghĩa", "cefr": "A1", "example": {"en": "An example.", "vi": "Ví dụ.", "source": "generated"}}
else:
    sense = {"source_id": "0123456789abcdef", "verdict": "ok", "reason": ""}
body = {"chunk": chunk, "tool": tool, "model": "stub", "items": [{"key": "a|noun", "senses": [sense]}]}
if mode == "invalid":
    body["items"][0]["senses"][0]["source_id"] = "nope"
if mode == "unknown_sid":
    body["items"][0]["senses"][0]["source_id"] = "fedcba9876543210"
with open(os.path.join(work, out, chunk + ".json"), "w") as f:
    json.dump(body, f)
'''


@pytest.fixture
def work(tmp_path):
    (tmp_path / "chunks").mkdir()
    for n in ("0001", "0002", "0003"):
        item = {"key": "a|noun", "headword": "a", "pos": "noun", "senses": [{"source_id": SID, "gloss": "g"}]}
        (tmp_path / "chunks" / f"{n}.json").write_text(json.dumps({"chunk": n, "items": [item]}))
    (tmp_path / "stub.py").write_text(STUB)
    return tmp_path


def run(work, *args, mode="ok"):
    env = {**os.environ, "DILIBOOK_WORK_DIR": str(work), "PYTHON": sys.executable, "STUB_MODE": mode,
           "DILIBOOK_AGENT_CMD": f"{sys.executable} {work / 'stub.py'}"}
    return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True)


def calls(work):
    log = work / "calls.log"
    return log.read_text().split("\n")[:-1] if log.exists() else []


def test_skips_finished_chunks(work):
    (work / "enriched").mkdir()
    (work / "enriched" / "0001.json").write_text("{}")
    result = run(work, "--tool", "claude", "--step", "enrich")
    assert result.returncode == 0, result.stderr
    assert calls(work) == ["claude enrich 0002", "claude enrich 0003"]


def test_claim_prevents_double_work(work):
    (work / "claims" / "0001.enrich").mkdir(parents=True)
    run(work, "--tool", "codex", "--step", "enrich")
    assert calls(work) == ["codex enrich 0002", "codex enrich 0003"]
    assert (work / "claims" / "0001.enrich").is_dir()
    assert not (work / "claims" / "0002.enrich").exists()


def test_release_stale_removes_old_claims(work):
    claim = work / "claims" / "0001.enrich"
    claim.mkdir(parents=True)
    old = time.time() - 3 * 3600
    os.utime(claim, (old, old))
    run(work, "--tool", "codex", "--step", "enrich", "--release-stale", "--max", "1")
    assert calls(work) == ["codex enrich 0001"]


def test_invalid_output_deleted_and_claim_released(work):
    result = run(work, "--tool", "claude", "--step", "enrich", "--max", "1", mode="invalid")
    assert result.returncode == 0, result.stderr
    assert not (work / "enriched" / "0001.json").exists()
    assert not (work / "claims" / "0001.enrich").exists()
    assert "0001" in result.stdout + result.stderr


def test_output_with_source_id_not_in_chunk_deleted_for_redo(work):
    result = run(work, "--tool", "claude", "--step", "enrich", "--max", "1", mode="unknown_sid")
    assert result.returncode == 0, result.stderr
    assert not (work / "enriched" / "0001.json").exists()
    assert "unknown source_id" in result.stderr


def test_agent_failure_stops_loop_and_releases_claim(work):
    result = run(work, "--tool", "claude", "--step", "enrich", mode="fail")
    assert result.returncode == 3
    assert calls(work) == ["claude enrich 0001"]
    assert not (work / "claims" / "0001.enrich").exists()


def test_review_refuses_same_tool(work):
    run(work, "--tool", "claude", "--step", "enrich", "--max", "1")
    run(work, "--tool", "claude", "--step", "review")
    assert calls(work) == ["claude enrich 0001"]
    result = run(work, "--tool", "claude", "--step", "review", "--allow-same-tool")
    assert result.returncode == 0, result.stderr
    assert calls(work)[-1] == "claude review 0001"
    assert (work / "reviewed" / "0001.json").exists()


def test_max_limits_chunks(work):
    run(work, "--tool", "claude", "--step", "enrich", "--max", "2")
    assert calls(work) == ["claude enrich 0001", "claude enrich 0002"]


def test_bad_arguments_rejected(work):
    assert run(work, "--tool", "gemini", "--step", "enrich").returncode == 2
