"""Live control room: the report page, its data, and the ledger as a server-sent event stream.

Standard library only. Run `synora serve` next to `synora forge` and watch candidates
move through the gates as the ledger grows.
"""

from __future__ import annotations

import json
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from synora.paths import RUNS
from synora.report import PLACEHOLDER, TEMPLATE, collect

POLL_SECONDS = 0.5
KEEPALIVE_SECONDS = 15


class _Data:
    """collect() is not free; share one result between requests for a moment."""

    def __init__(self, run_ids: list[str] | None, ttl: float = 1.0):
        self.run_ids = run_ids
        self.ttl = ttl
        self._lock = threading.Lock()
        self._value: bytes = b""
        self._at = 0.0

    def get(self) -> bytes:
        with self._lock:
            if time.monotonic() - self._at > self.ttl:
                self._value = json.dumps(collect(self.run_ids), ensure_ascii=False).encode()
                self._at = time.monotonic()
            return self._value


def _ledgers(run_ids: list[str] | None) -> list[Path]:
    if run_ids:
        return [RUNS / r / "ledger.jsonl" for r in run_ids]
    return sorted(RUNS.glob("*/ledger.jsonl"))


def make_handler(run_ids: list[str] | None):
    data = _Data(run_ids)
    page = TEMPLATE.read_text(encoding="utf-8").replace(PLACEHOLDER, "null", 1).encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # quiet
            return

        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send(page, "text/html; charset=utf-8")
            elif path == "/api/data":
                self._send(data.get(), "application/json")
            elif path == "/api/events":
                self._stream()
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def _stream(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            # Start at the current end of every ledger: the page already has the history.
            offsets = {p: p.stat().st_size if p.exists() else 0 for p in _ledgers(run_ids)}
            quiet = time.monotonic()
            try:
                while True:
                    sent = False
                    for path in _ledgers(run_ids):
                        start = offsets.get(path, 0)
                        size = path.stat().st_size if path.exists() else 0
                        if size <= start:
                            continue
                        with path.open("rb") as fh:
                            fh.seek(start)
                            chunk = fh.read(size - start)
                        complete = chunk[: chunk.rfind(b"\n") + 1]
                        offsets[path] = start + len(complete)
                        for line in complete.splitlines():
                            if line.strip():
                                self.wfile.write(b"data: " + line + b"\n\n")
                                sent = True
                    if sent:
                        self.wfile.flush()
                        quiet = time.monotonic()
                    elif time.monotonic() - quiet > KEEPALIVE_SECONDS:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        quiet = time.monotonic()
                    time.sleep(POLL_SECONDS)
            except (BrokenPipeError, ConnectionResetError):
                return

    return Handler


def serve(host: str, port: int, run_ids: list[str] | None = None) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(run_ids))
    server.daemon_threads = True
    return server
