import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dilibook_dict.sources import SourceSpec, download_all

FILES = {"/a.txt": b"alpha\n" * 100, "/b.txt": b"beta\n" * 50}


class _Handler(BaseHTTPRequestHandler):
    requests: list[str] = []

    def do_GET(self):
        type(self).requests.append(self.path)
        if self.path == "/broken.txt":
            self.send_response(200)
            self.send_header("Content-Length", "1000")
            self.end_headers()
            self.wfile.write(b"x" * 10)
            self.wfile.flush()
            self.close_connection = True
            return
        body = FILES.get(self.path)
        if body is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    _Handler.requests = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _specs(base, *names):
    return {
        name: SourceSpec(name=name, url=f"{base}/{name}.txt", filename=f"{name}.txt",
                         licence="CC BY 4.0", attribution=f"{name} authors")
        for name in names
    }


def test_download_writes_file_and_record(server, tmp_path):
    records = download_all(tmp_path, sources=_specs(server, "a", "b"))
    for name in ("a", "b"):
        body = FILES[f"/{name}.txt"]
        assert (tmp_path / f"{name}.txt").read_bytes() == body
        assert records[name].sha256 == hashlib.sha256(body).hexdigest()
        assert records[name].bytes == len(body)
        assert records[name].licence == "CC BY 4.0"
    saved = json.loads((tmp_path / "sources.json").read_text())
    assert saved["a"]["sha256"] == records["a"].sha256


def test_download_skips_existing_complete_file(server, tmp_path):
    download_all(tmp_path, sources=_specs(server, "a"))
    _Handler.requests = []
    records = download_all(tmp_path, sources=_specs(server, "a"))
    assert _Handler.requests == []
    assert records["a"].bytes == len(FILES["/a.txt"])


def test_partial_download_is_not_kept(server, tmp_path):
    with pytest.raises(Exception):
        download_all(tmp_path, sources=_specs(server, "broken"))
    assert not (tmp_path / "broken.txt").exists()
