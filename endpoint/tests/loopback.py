"""Serves the parts of httpbin the contract tests use, on loopback.

Standard library only, so the suite needs neither a network nor an
httpbin install. Every answer follows httpbin's own shape, which is what
lets the `httpbin` example run against either.
"""
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from typing import Any
from urllib.parse import parse_qs, urlsplit
import email.policy
import base64
import email
import gzip
import json


__all__ = (
    "LoopbackServer",
    "Handler",
)


XML = b"""<?xml version='1.0' encoding='us-ascii'?>

<!--  A SAMPLE set of slides  -->

<slideshow
    title="Sample Slide Show"
    date="Date of publication"
    author="Yours Truly"
    >

    <!-- TITLE SLIDE -->
    <slide type="all">
      <title>Wake up to WonderWidgets!</title>
    </slide>

    <!-- OVERVIEW -->
    <slide type="all">
        <title>Overview</title>
        <item>Why <em>WonderWidgets</em> are great</item>
        <item/>
        <item>Who <em>buys</em> WonderWidgets</item>
    </slide>

</slideshow>
"""


class Handler(BaseHTTPRequestHandler):
    """Answers one connection, which may carry several requests."""

    protocol_version = "HTTP/1.1"
    server: LoopbackServer

    def log_message(self, format: str, *args: Any) -> None:
        """Stay silent; pytest shows failures, not traffic."""

    def setup(self) -> None:
        """Count the connection, so a test can see one being reused."""
        super().setup()
        self.server.connections += 1

    # ── Replies ──────────────────────────────────────────────────────────────

    def reply(
        self,
        status:  int            = 200,
        content: bytes          = b"",
        media:   str | None     = None,
        **extra: str,
    ) -> None:
        """Send one complete response."""
        self.send_response(status)
        if media:
            self.send_header("Content-Type", media)
        for name, value in extra.items():
            self.send_header(name.replace("_", "-"), value)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def reply_json(self, body: Any, status: int = 200, **extra: str) -> None:
        """Send one JSON response."""
        content = json.dumps(body).encode()
        self.reply(status, content, "application/json", **extra)

    def echo(self, body: bytes) -> dict[str, Any]:
        """Return the request described the way httpbin does."""
        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
        media = self.headers.get("Content-Type", "")
        found: dict[str, Any] = {
            "args":    {k: v if len(v) > 1 else v[0] for k, v in query.items()},
            "headers": dict(self.headers.items()),
            "url":     self.server.url + self.path,
            "method":  self.command,
            "data":    "",
            "form":    {},
            "files":   {},
            "json":    None,
        }
        if media.startswith("application/x-www-form-urlencoded"):
            form = parse_qs(body.decode(), keep_blank_values=True)
            found["form"] = {k: v[0] for k, v in form.items()}
        elif media.startswith("multipart/form-data"):
            head    = f"Content-Type: {media}\r\n\r\n".encode()
            message = email.message_from_bytes(
                head + body, policy=email.policy.HTTP,
            )
            for part in message.iter_parts():
                name    = part.get_param("name", header="content-disposition")
                content = part.get_payload(decode=True).decode()
                kind    = "files" if part.get_filename() else "form"
                found[kind][name] = content
        elif body:
            found["data"] = body.decode()
            if media.startswith("application/json"):
                found["json"] = json.loads(body)
        return found

    # ── Routes ───────────────────────────────────────────────────────────────

    def handle_request(self) -> None:
        """Answer one request by its path."""
        size = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(size)
        path = urlsplit(self.path).path

        _, name, *rest = path.split("/")
        self.server.requests.append((self.command, path))

        match name, rest:
            case ("get" | "post" | "put" | "patch" | "delete"), []:
                self.reply_json(self.echo(body), X_Served_By="loopback")
            case "set-cookie", []:
                self.reply(Set_Cookie="session=first; Path=/")
            case "status", [code]:
                self.reply(int(code))
            case "redirect", [times]:
                left  = int(times) - 1
                where = f"/redirect/{left}" if left else "/get"
                self.reply(302, Location=where)
            case "see-other", []:
                self.reply(303, Location="/get")
            case "elsewhere", []:
                self.reply(302, Location=f"{self.server.other}/get")
            case "delay", [seconds]:
                self.server.waiting.set()
                self.server.released.wait(float(seconds))
                self.reply_json(self.echo(body))
            case "bytes", [size]:
                self.reply(content=bytes(i % 256 for i in range(int(size))))
            case "gzip", []:
                content = gzip.compress(b'{"gzipped": true}')
                extra   = {"Content_Encoding": "gzip"}
                self.reply(200, content, "application/json", **extra)
            case "xml", []:
                self.reply(content=XML, media="application/xml")
            case "robots.txt", []:
                self.reply(content=b"Disallow: /deny\n", media="text/plain")
            case "malformed", []:
                self.reply(content=b'{"cut', media="application/json")
            case "truncated", []:
                self.send_response(200)
                self.send_header("Content-Length", "1000")
                self.end_headers()
                self.wfile.write(b"short")
                self.close_connection = True
            case "dropped", []:
                self.close_connection = True
            case "garbage", []:
                self.wfile.write(b"this is not HTTP\r\n\r\n")
                self.close_connection = True
            case "cut-chunk", []:
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                self.wfile.write(b"5\r\nhello\r\nnot-a-size\r\n")
                self.close_connection = True
            case "flaky", [key]:
                self.server.failures[key] = self.server.failures.get(key, 0) + 1
                if self.server.failures[key] < 3:
                    self.reply(503)
                else:
                    self.reply_json(self.echo(body))
            case "cache", []:
                if self.headers.get("If-None-Match") == '"v1"':
                    self.reply(304, ETag='"v1"')
                else:
                    self.reply_json({"cached": True}, ETag='"v1"')
            case "basic-auth", [user, password]:
                raw    = base64.b64encode(f"{user}:{password}".encode()).decode()
                passed = self.headers.get("Authorization") == f"Basic {raw}"
                self.challenge(passed, "Basic", user=user)
            case "bearer", []:
                scheme, _, token = self.headers.get("Authorization", "").partition(" ")
                self.challenge(scheme == "Bearer", "Bearer", token=token)
            case _:
                self.reply(404)

    def challenge(self, passed: bool, scheme: str, **found: str) -> None:
        """Answer an authentication check."""
        if passed:
            self.reply_json({"authenticated": True, **found})
        else:
            self.reply(401, WWW_Authenticate=f'{scheme} realm="test"')

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = handle_request


class LoopbackServer(ThreadingHTTPServer):
    """A server on a free loopback port, running in its own thread.

    Attributes
    ----------
    other : `str`
        Another origin to redirect to.
    connections : `int`
        Connections accepted so far.
    released : `Event`
        Set to end every ``/delay`` early, which closing does.
    waiting : `Event`
        Set once a ``/delay`` has arrived, so a test need not guess when.
    """

    daemon_threads = True
    # Room for a test that opens many connections at once; the default is 5.
    request_queue_size = 128

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.other       = ""
        self.connections = 0
        self.released    = Event()
        self.waiting     = Event()
        self.requests: list[tuple[str, str]] = []
        self.failures: dict[str, int]        = {}
        self.thread = Thread(target=self.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        """Return this server's origin."""
        return f"http://127.0.0.1:{self.server_address[1]}"

    def __enter__(self) -> LoopbackServer:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.released.set()
        self.shutdown()
        self.server_close()
        self.thread.join()

    def handle_error(self, request: Any, client_address: Any) -> None:
        """Ignore a client that hung up, which several tests do."""
