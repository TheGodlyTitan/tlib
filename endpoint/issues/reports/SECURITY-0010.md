---
id: SECURITY-0010
title: "A 230-byte answer from a server can freeze the whole program for seconds or hours"
type: security
severity: medium
status: fixed
where: "src/endpoint/messages/text.py:23-25"
symbol: "decode_text"
files:
  - "src/endpoint/messages/text.py"
  - "src/endpoint/messages/lines.py"
  - "src/endpoint/codecs/xml_codec.py"
  - "tests/test_messages.py"
  - "tests/test_lines.py"
depends: []
after: []
known_as:
  - "HUNT-002/messages.text-01"
question: "Refuse to read any body as `punycode` or `idna`, small ones and a caller's own `Response.text(\"idna\")` included, which work today? Recommended: Yes, since both are encodings for host names, no body is written in them, and `XMLCodec` refuses both already."
answer: "recommended"
note: ""
commits:
  - "5bcd2c7e1ec5528727eb84ec122faac9bfeb84bb"
  - "0cc86b1c6054f19ae0bf84d666f3ba10b424c848"
duplicate_of: ""
---

## Problem

A server names `punycode` or `idna` as the charset of its answer. Python's `punycode` decoder takes four times as long when the body doubles, and `idna` takes 2 to 5 s for each MB. Compressed, a tiny answer is enough, and the call's deadline does not stop it. In an async program every other task stops too.

- **Actual:** 200,000 bytes, sent as 230, take 6 to 9 s, with `deadline=1`. By the same growth 2 MB takes over ten minutes and 10 MB hours; those were not run. With `idna`, 4 MB, sent as 8 KB, take 9 s and are then returned with no error.
- **Expected:** A `ResponseDecodingError` at once, as for any charset that cannot be used. `XMLCodec` already refuses both as "too slow to run over a body a server chose".
- **Who meets it:** Any client reading text, CSV, a form or lines, such as `bodies.text()` in `examples/httpbin/client.py`, from a server that is hostile or taken over. The deadline is silently ignored, so medium. No ordinary server sends it, so not high; nothing is lost and no secret leaves, so not serious.

## Evidence

```python
import asyncio, gzip, time
import httpx2
from endpoint import AsyncClient, AsyncHTTPXTransport, Client, HTTPXTransport, EndpointError
def wire(size):
    packed = gzip.compress(b"9" * size)
    return len(packed), httpx2.MockTransport(lambda request: httpx2.Response(200, headers={
        "Content-Type": "text/plain; charset=punycode", "Content-Encoding": "gzip"}, content=packed))
def run(size):
    sent, w = wire(size); start = time.perf_counter()
    try: Client("https://a.test", transport=HTTPXTransport(transport=w), deadline=1).request("GET", "/", str)
    except EndpointError as exc: print(size, "bytes,", sent, "on the wire:", type(exc).__name__, f"after {time.perf_counter() - start:.1f} s, deadline 1 s")
for size in (50_000, 100_000, 200_000): run(size)
async def main():
    ticks = []
    async def tick():
        while True: ticks.append(time.perf_counter()); await asyncio.sleep(.01)
    task = asyncio.create_task(tick()); await asyncio.sleep(.05)
    try: await AsyncClient("https://a.test", transport=AsyncHTTPXTransport(transport=wire(200_000)[1])).request("GET", "/", str)
    except EndpointError: pass
    await asyncio.sleep(.05); task.cancel()
    print("async: every other task stopped for", f"{max(b - a for a, b in zip(ticks, ticks[1:])):.1f} s")
asyncio.run(main())
```

```text
50000 bytes, 84 on the wire: ResponseDecodingError after 0.6 s, deadline 1 s
100000 bytes, 133 on the wire: ResponseDecodingError after 2.1 s, deadline 1 s
200000 bytes, 230 on the wire: ResponseDecodingError after 6.9 s, deadline 1 s
async: every other task stopped for 6.1 s
```

Python 3.14.3, httpx2 2.18.1. On 3.12.10 the last two lines say 8.7 s and 7.6 s, and with httpx2 2.0.0 6.3 s and 5.9 s.

The same for `idna`:

```python
import gzip, time, httpx2
from endpoint import Client, HTTPXTransport
for size in (1_000_000, 4_000_000):
    packed = gzip.compress(b"xn--bcher-kva." * (size // 14))
    w = httpx2.MockTransport(lambda request: httpx2.Response(200, headers={
        "Content-Type": "text/plain; charset=idna", "Content-Encoding": "gzip"}, content=packed))
    start = time.perf_counter()
    Client("https://a.test", transport=HTTPXTransport(transport=w), deadline=1).request("GET", "/", str)
    print("idna", size, "bytes,", len(packed), f"on the wire: no error after {time.perf_counter() - start:.1f} s")
```

```text
idna 1000000 bytes, 1990 on the wire: no error after 2.3 s
idna 4000000 bytes, 7804 on the wire: no error after 9.0 s
```

## Cause

`decode_text` passes the server's charset straight to `bytes.decode` (`endpoint/src/endpoint/messages/text.py:25`). Python's `punycode` codec inserts characters one by one into a growing string, so its time grows with the square of the length. The `idna` codec runs slow Python code for each part between dots; its time grows evenly with the length. `LineReader` picks its decoder the same way (`endpoint/src/endpoint/messages/lines.py:30`).

## Context

- **Known as U-42, and the `punycode` part of U-68.** That part: `iter_lines` decodes each piece alone, so `b"bcher-fsa2k"` cut after 3 bytes gives wrong characters with no error. The fix ends that too.
- **Callers:** `Response.text`, `CSVCodec.decode`, `FormCodec.decode` and `XMLCodec._parse_root` use `decode_text`; `Stream.iter_lines` and `AsyncStream.iter_lines` use `LineReader`.
- **Same fault elsewhere:** None. Every other codec Python ships was timed with `text()` and `LineReader` over twelve kinds of 1 MB body: none took over 0.3 s.
- **Not the size alone:** A plain body of 200 MB, sent as 194 KB, takes 0.3 to 0.8 s. Endpoint has no limit on size, which is a separate matter.
- **Must keep working:** `test_a_codec_that_fails_outright_is_a_decoding_error`, `test_a_charset_that_reads_no_text_is_an_endpoint_error`, `test_xml_is_never_decoded_with_a_quadratic_codec` and the byte order mark rules.
- **Useful:** The two files repeat the rule for UTF-8 and its byte order mark. One helper can hold that and this. `QUADRATIC_CHARSETS` in `endpoint/src/endpoint/codecs/xml_codec.py` is then a second copy and can go: `_parse_root` reaches `decode_text`, which refuses the same two. No other finding of this area touches these source files.

Legacy HUNT-002/messages.text-01 · local/endpoint/hunts/002/findings.md:73 · local/endpoint/hunts/002/modules/messages.text.md:6

`endpoint/src/endpoint/messages/text.py:23-25`, `decode_text`; `endpoint/src/endpoint/messages/lines.py:29-38`, `LineReader.__init__`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 5bcd2c7 0cc86b1.

HUNT-001/U-42 · remaining.md:236 · **U-42**, `messages.text`: A response charset of `punycode` makes `CSVCodec` decoding slower than the body grows (50 KB took 0.09 s, 200 KB took 0.75 s), so a hostile server could hold up a client; `Response.text()` and `FormCodec` probably behave the same but were not tested. From codecs.xml_codec-01.

HUNT-001/U-68 · remaining.md:245 · **U-68**, `messages.lines`: `iter_lines` decodes a `punycode` or `idna` body piece by piece, which can give wrong text where `text()` is right, and gives no lines for a body that is only a cut-off UTF-8 byte order mark, which `text()` refuses. From messages.lines-02.

## Fix

Choose the codec in one helper that both readers use, and refuse the two host name codecs there. The callers already turn `LookupError` into `ResponseDecodingError`. In `xml_codec.py`, delete `QUADRATIC_CHARSETS`, the check that uses it and `import codecs`.

```python
# messages/text.py
HOST_CODECS = frozenset({"idna", "punycode"})
"""Codecs for host names, far too slow for a large body."""


def body_codec(charset: str) -> str:
    """Return the name of the codec that reads a body in `charset`.

    The one for UTF-8 drops a byte order mark.

    Raises
    ------
    `LookupError`
        If Python has no codec for it, or it is one for host names.
    """
    name = codecs.lookup(charset).name
    if name in HOST_CODECS:
        raise LookupError(f"{charset} is for host names, not for a body")
    return "utf-8-sig" if name == "utf-8" else charset

# decode_text, inside its try
        return content.decode(body_codec(named))

# LineReader.__init__, in place of codecs.lookup and the utf-8-sig line
            name = body_codec(self.charset)
```

- **Tried:** Yes: every line above takes 0.0 s, the `punycode` ones on httpx2 2.0.0 too. The full suite passes on 3.12 and 3.14 with this, this area's other fixes and messages.options-01 applied together; ruff, mypy and pyright are clean.
- **Behavior changes:** A body labelled `punycode` or `idna`, or read with `text("punycode")` or `text("idna")`, raises `ResponseDecodingError`. That includes a plain ASCII body labelled `idna`, which is read today.
- **Trade-offs:** The message says the body "is not valid punycode", which is not quite the reason.
- **Rejected:** Refusing `punycode` alone: `idna` then still stops the program for 9 s with 8 KB. Limiting the size of a body: a larger change that would refuse good answers.

## Test

In `endpoint/tests/test_messages.py`: `decode_text(b"abc-", "Punycode")` and `decode_text(b"abc.", "IDNA")` raise `ResponseDecodingError`. In `endpoint/tests/test_lines.py`, both modes: `iter_lines` over the same bodies, labelled so, raises it. Both bodies are read today, so no time limit is needed. Run with `decode_text` and `LineReader`: they fail today and pass with the fix.

## Verified

Reproduced on 3.12 (11.4 s, async 8.9 s) and 3.14 (11.0 s, 8.5 s), with other work running. The charset is the cause, not the size. The report said `idna` is fast; its bodies held no `xn--` names. It is not, so the Question, Fix, Files and Test now cover it, and the copy of the list in `xml_codec.py` goes. Severity kept.
