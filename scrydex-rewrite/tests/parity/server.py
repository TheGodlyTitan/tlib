"""A local HTTP server that answers both SDKs with the same records."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qsl, urlsplit
import json

from endpoint import Request

from support.fake_api import FakeAPI

if TYPE_CHECKING:
    from collections.abc import Iterator


__all__ = (
    "serving",
)


@contextmanager
def serving(served: dict[str, Any]) -> Iterator[str]:
    """Serve records on this machine, and yield the address.

    A card ID ``status-NNN`` answers with that status. ``/_parity/requests``
    returns the requests since it was last asked, and ``/_parity/change``
    changes fields of a record.
    """
    api = FakeAPI(served)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            """Answer as the API does."""
            parts  = urlsplit(self.path)
            query  = tuple(parse_qsl(parts.query))
            answer = api(Request("GET", parts.path, query))
            _, _, status = parts.path.partition("/status-")
            if status:
                self.reply(int(status), {"error": f"refused {status}"})
            else:
                self.reply(answer.status_code, json.loads(answer.content))

        def do_POST(self) -> None:
            """Answer the scenario's own questions."""
            length = int(self.headers["Content-Length"])
            body   = json.loads(self.rfile.read(length))
            if self.path == "/_parity/change":
                api.served[body["path"]] |= body["changes"]
                self.reply(200, None)
                return
            seen, api.requests = api.requests, []
            self.reply(200, [[path, sorted(q.items())] for path, q in seen])

        def reply(self, status: int, body: Any) -> None:
            """Send a JSON answer."""
            content = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *args: Any) -> None:
            """Say nothing."""

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.daemon_threads = True
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
