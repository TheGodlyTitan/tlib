"""Covers a stream read by line, in both modes."""
from __future__ import annotations
import asyncio
import json

import pytest

from endpoint import ResponseDecodingError, Response

from library import BLOCKING


def read_lines(mode, chunks, kind="text/plain", stop=None):
    """Return the lines one body gives, and whether its stream closed."""
    head = Response(200, {"content-type": kind})

    async def later():
        for chunk in chunks:
            yield chunk

    async def close(): ...

    async def go():
        stream = mode.stream(head, later(), close)
        lines  = stream.iter_lines()
        found  = [line async for line in lines] if stop is None else [
            await anext(lines) for _ in range(stop)
        ]
        await lines.aclose()
        return found, stream.closed

    if mode is not BLOCKING:
        return asyncio.run(go())
    stream = mode.stream(head, iter(chunks), lambda: None)
    lines  = stream.iter_lines()
    found  = list(lines) if stop is None else [next(lines) for _ in range(stop)]
    lines.close()
    return found, stream.closed


BODY = "data: caf\u00e9\r\n\r\none\ntwo\rthree\u2028still\n\nlast".encode()


@pytest.mark.parametrize("size", [1, 2, 3, 7, 100])
def test_lines_do_not_depend_on_where_chunks_end(mode, size):
    chunks = [BODY[at:at + size] for at in range(0, len(BODY), size)]
    assert read_lines(mode, chunks) == ([
        "data: caf\u00e9", "", "one", "two", "three\u2028still", "", "last",
    ], True)


@pytest.mark.parametrize("chunks, lines", [
    ([], []), ([b""], []), ([b"\n"], [""]), ([b"a\n"], ["a"]),
    ([b"a\r"], ["a"]), ([b"\xef\xbb", b"\xbfa\n"], ["a"]),
])
def test_an_ending_is_not_a_line_of_its_own(mode, chunks, lines):
    assert read_lines(mode, chunks) == (lines, True)


def test_a_mark_is_dropped_however_utf_8_is_spelled(mode):
    kind = "text/plain; charset=UTF-8"
    assert read_lines(mode, [b"\xef\xbb\xbfa\n"], kind)[0] == ["a"]


def test_the_charset_named_is_read(mode):
    kind = "text/plain; charset=utf-16-le"
    body = "\u010a\nb".encode("utf-16-le")
    assert read_lines(mode, [body[:3], body[3:]], kind)[0] == ["\u010a", "b"]


@pytest.mark.parametrize("chunks, kind", [
    ([b"\xff\n"], "text/plain"), ([b"a\n\xc3"], "text/plain"),
    ([b"a\n"], "text/plain; charset=nope"),
])
def test_a_body_that_is_not_text_is_an_endpoint_error(mode, chunks, kind):
    with pytest.raises(ResponseDecodingError, match="not valid"):
        read_lines(mode, chunks, kind)


def test_a_line_arrives_before_the_body_ends_and_leaving_closes_it(mode):
    def chunks():
        yield b'{"a": 1}\n'
        pytest.fail("read past the first line")

    found, closed = read_lines(mode, chunks(), stop=1)
    assert ([json.loads(line) for line in found], closed) == ([{"a": 1}], True)


def test_a_break_out_of_the_lines_closes_the_stream(mode):
    head = Response(200, {"content-type": "text/plain"})

    async def later():
        yield b"a\nb\n"

    async def close(): ...

    async def go():
        stream = mode.stream(head, later(), close)
        async for _ in stream.iter_lines():
            break
        # The dropped iterator is closed by the event loop, not at once.
        await asyncio.sleep(0.01)
        return stream.closed

    if mode is not BLOCKING:
        assert asyncio.run(go())
        return
    stream = mode.stream(head, iter([b"a\nb\n"]), lambda: None)
    for _ in stream.iter_lines():
        break
    assert stream.closed


@pytest.mark.parametrize("charset", [
    "base64", "hex", "rot13", "zip", "bz2", "uu", "quopri", "undefined", "a\0b",
])
def test_a_charset_that_reads_no_text_is_an_endpoint_error(mode, charset):
    kind = f"text/plain; charset={charset}"
    with pytest.raises(ResponseDecodingError, match="not valid"):
        read_lines(mode, [b"a\n"], kind)


@pytest.mark.parametrize("charset, body", [
    ("utf-16", "a\nb".encode("utf-16")),
    ("utf-16", "a\nb".encode("utf-16-le")),
    ("utf-16", "a\nb".encode("utf-16-be")),
    ("utf-16", b"\xfe\xff\x00a"),
    ("utf-16", b"a"),
    ("utf-32", "a\nb".encode("utf-32")),
    ("utf-32", "a\nb".encode("utf-32-le")),
    ("utf-32", "a\nb".encode("utf-32-be")),
    ("utf-32", b"\x00\x00\xfe\xff\x00\x00\x00a"),
    ("utf-32", b"\xff\xfe"),
    ("utf-8", b"\xef"),
    ("utf-8-sig", b"\xef\xbb"),
    ("punycode", "caf\u00e9\nb".encode("punycode")),
    ("punycode", b"\x00\x00"),
    ("idna", b"xn--\n"),
])
def test_lines_agree_with_the_text_of_the_whole_body(mode, charset, body):
    kind = f"text/plain; charset={charset}"
    try:
        expected = Response(200, {"content-type": kind}, body).text().split()
    except ResponseDecodingError:
        expected = None

    for at in range(len(body) + 1):
        try:
            found = read_lines(mode, [body[:at], body[at:]], kind)[0]
        except ResponseDecodingError:
            found = None
        assert found == expected


@pytest.mark.parametrize("charset", ["utf-16", "utf-32"])
def test_a_line_without_a_byte_order_mark_arrives_before_the_body_ends(
    mode, charset,
):
    def chunks():
        yield "a\n".encode(charset.replace("-", "_") + "_le")
        pytest.fail("read past the first line")

    kind = f"text/plain; charset={charset}"
    assert read_lines(mode, chunks(), kind, stop=1) == (["a"], True)


def test_an_unreadable_line_closes_the_stream(mode):
    head   = Response(200, {"content-type": "text/plain; charset=utf-16"})
    closed = []

    async def later():
        yield b"a"

    async def close():
        closed.append(True)

    async def go():
        stream = mode.stream(head, later(), close)
        with pytest.raises(ResponseDecodingError):
            async for _ in stream.iter_lines():
                pass

    if mode is BLOCKING:
        stream = mode.stream(head, iter([b"a"]), lambda: closed.append(True))
        with pytest.raises(ResponseDecodingError):
            list(stream.iter_lines())
    else:
        asyncio.run(go())
    assert closed == [True]
