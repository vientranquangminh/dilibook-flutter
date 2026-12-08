import gzip
import hashlib
import json
import os
import subprocess
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "fetch-dictionary.sh"
DB = b"SQLite format 3\x00" + b"x" * 100


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture
def served(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "dictionary-v1.sqlite.gz").write_bytes(gzip.compress(DB, mtime=0))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Quiet, directory=str(site)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield tmp_path, f"http://127.0.0.1:{httpd.server_address[1]}/dictionary-v1.sqlite.gz", site
    httpd.shutdown()


def _run(tmp_path, url, sha, *args):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": "1", "url": url, "sha256": sha,
                                    "dev": {"version": "1", "url": url, "sha256": sha}}))
    env = {**os.environ, "DILIBOOK_MANIFEST": str(manifest), "DILIBOOK_DICT_DIR": str(tmp_path / "out")}
    return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True)


def test_fetch_verifies_checksum(served):
    tmp_path, url, site = served
    sha = hashlib.sha256((site / "dictionary-v1.sqlite.gz").read_bytes()).hexdigest()
    result = _run(tmp_path, url, sha)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out" / "dictionary.sqlite").read_bytes() == DB
    assert _run(tmp_path, url, sha, "--dev").returncode == 0


def test_fetch_rejects_bad_checksum(served):
    tmp_path, url, _ = served
    result = _run(tmp_path, url, "0" * 64)
    assert result.returncode != 0
    assert not (tmp_path / "out" / "dictionary.sqlite").exists()
    assert not list((tmp_path / "out").glob("*"))


def test_fetch_fails_when_manifest_has_no_release(served):
    tmp_path, _, _ = served
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": None, "url": None, "sha256": None, "dev": None}))
    env = {**os.environ, "DILIBOOK_MANIFEST": str(manifest), "DILIBOOK_DICT_DIR": str(tmp_path / "out")}
    result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "no dictionary release" in result.stderr
