#!/usr/bin/env python3
"""Twin Studio from a snapshot: the built client and the recorded answers of a public audience, served on this computer alone.

Standard library only, and no request leaves this computer. Run `python3 serve.py`, then open the address it prints. The folder beside this file holds
web/ (the built client) and snapshot/ (index.json and files/, written by tools/twin_studio_snapshot.py); TWIN_STUDIO_SNAPSHOT_WEB and
TWIN_STUDIO_SNAPSHOT_DATA name other folders and TWIN_STUDIO_SNAPSHOT_PORT another port. Nothing is computed here: an answer the snapshot holds is
sent as recorded, a route that starts work answers what the application answers in Read-Only mode, and a page address opens the client.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote

HERE = Path(__file__).resolve().parent
WEB = Path(os.environ.get("TWIN_STUDIO_SNAPSHOT_WEB", HERE / "web")).resolve()
DATA = Path(os.environ.get("TWIN_STUDIO_SNAPSHOT_DATA", HERE / "snapshot")).resolve()
PORT = int(os.environ.get("TWIN_STUDIO_SNAPSHOT_PORT", "7870"))
INDEX = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
ROUTES = [(row["method"], re.compile(row["pattern"]), row) for row in INDEX["routes"]]
SAFE = "-_.!~*'()"


def canonical(address: str) -> str:
    """An address in the one written form the snapshot's index uses."""
    path, _, query = address.split("#", 1)[0].partition("?")
    pairs = sorted(parse_qsl(query, keep_blank_values=True))
    encoded = "&".join(f"{quote(name, safe=SAFE)}={quote(value, safe=SAFE)}" for name, value in pairs)
    return "/".join(quote(unquote(part), safe=SAFE) for part in path.split("/")) + ("?" + encoded if encoded else "")


class Recorded(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send(self, status: int, kind: str, body: bytes | None = None, file: Path | None = None) -> None:
        size = len(body) if body is not None else file.stat().st_size
        first, last = 0, size - 1
        span = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "")) if file is not None and status == 200 and size else None
        if span and (span.group(1) or span.group(2)):
            first = int(span.group(1)) if span.group(1) else max(size - int(span.group(2)), 0)
            last = min(int(span.group(2)), last) if span.group(1) and span.group(2) else last
            status = 206 if first <= last else 416
        self.send_response(status)
        for name, value in {**INDEX.get("headers", {}), "Content-Type": kind, "Accept-Ranges": "bytes", "Cache-Control": "no-store"}.items():
            self.send_header(name, value)
        if status == 206:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        length = 0 if status == 416 else last - first + 1
        self.send_header("Content-Length", str(length))
        self.end_headers()
        if self.command == "HEAD" or not length:
            return
        if body is not None:
            self.wfile.write(body)
            return
        with file.open("rb") as held:
            held.seek(first)
            while length > 0 and (chunk := held.read(min(1 << 20, length))):
                self.wfile.write(chunk)
                length -= len(chunk)

    def say(self, answer: dict) -> None:
        self.send(int(answer["status"]), "application/json", json.dumps({"detail": answer["detail"]}).encode("utf-8"))

    def reply(self) -> None:
        address = canonical(self.path)
        path = address.partition("?")[0]
        method = "GET" if self.command == "HEAD" else self.command
        if path == INDEX["prefix"] or path.startswith(INDEX["prefix"] + "/"):
            held = INDEX["answers"].get(f"{method} {address}")
            if held:
                # an answer the index names whose file was left out of this copy (a large film or document kept apart) says so
                return self.send(200, held[1], file=DATA / held[0]) if (DATA / held[0]).is_file() else self.say(INDEX["left_out"])
            said = INDEX.get("others", {}).get(f"{method} {address}")
            if said:
                return self.say({"status": said[0], "detail": said[1]})
            route = next((row for verb, pattern, row in ROUTES if (verb == method or verb == "WEBSOCKET" and method == "GET") and pattern.match(unquote(path))), None)
            if method != "GET" or (route and route["method"] == "WEBSOCKET"):
                return self.say(INDEX["read_only"])
            return self.say(route if route and "detail" in route else INDEX["not_kept"])
        if method != "GET":
            return self.say(INDEX["read_only"])
        file = (WEB / unquote(path).lstrip("/")).resolve()
        if not (file.is_file() and file.is_relative_to(WEB)):
            if path.startswith("/static/"):
                return self.say(INDEX["not_kept"])
            file = WEB / "index.html"
        return self.send(200, mimetypes.guess_type(file.name)[0] or "application/octet-stream", file=file)

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = reply

    def log_message(self, form: str, *args: object) -> None:  # noqa: ARG002 - the signature the server calls
        print(f"{self.command} {self.path} {args[1] if len(args) > 1 else ''}", flush=True)


class Quiet(ThreadingHTTPServer):
    def handle_error(self, request: object, client_address: object) -> None:
        # a reader who leaves a page while an answer is being sent is no fault to report
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


if __name__ == "__main__":
    server = Quiet(("127.0.0.1", PORT), Recorded)
    print(f"Twin Studio, recorded {INDEX['captured_utc']}, {len(INDEX['answers'])} answers: open http://127.0.0.1:{server.server_address[1]}/ (Ctrl+C stops it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)
