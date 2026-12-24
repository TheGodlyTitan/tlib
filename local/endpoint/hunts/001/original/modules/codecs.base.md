# codecs.base
Verdict: minor changes
Verified: 2026-12-23, 6 confirmed, 0 revised, 0 rejected

## codecs.base-01: `Codec.encode` does not say a `text/` codec must return UTF-8
- Verdict:   confirmed -- both calls rerun on 3.12 and 3.14 with the same output; the docstring alone passes the suite, ruff and mypy
- Final severity: low
- Where:     `Codec.encode`, lines 27-35
- Type:      contract
- Severity:  low
- Problem:   For a `text/` type whose `Content-Type` names a charset, the engine reads the codec's output as UTF-8 and writes it again in that charset (`engine/bodies.py` lines 65-66, `content.decode("utf-8")`). The protocol only says "Return plain values serialised in this format". `encode` gets no charset, so the author of a codec for one API may write that API's charset inside `encode`. The call then fails. `docs/guides/extending.md` says nothing about it either. No example client does this.
- Evidence:  Run on 3.12 and 3.14:

      from endpoint import Client, CSVCodec
      from endpoint.testing import MockTransport, Route

      class Latin1CSV(CSVCodec):
          def encode(self, value):
              return super().encode(value).decode("utf-8").encode("latin-1")

      def send(label):
          class Api(Client):
              HOST = "https://api.test"
              CODECS = {"text/csv": Latin1CSV()}
          t = MockTransport([Route.json("POST", "/x", {})])
          Api(transport=t).request("POST", "/x", None, body=[{"a": "\u00e9"}], media_type=label)
          return t.last.content

      send("text/csv")                    # b'a\r\n\xe9\r\n'
      send("text/csv; charset=latin-1")   # UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3
- Fix:       Say it in the docstring:

      """Return plain values serialised in this format.

      A codec for a ``text/`` type returns UTF-8. The client writes it in
      the charset the request's ``Content-Type`` names.

      Raises
      ...

  The raw error itself is codecs.base-E1.
- Trade-off: No runtime or signature change. The sentence asks a little more than the code does today: a `text/` codec that returns another charset still works when the label names no charset (first call above). Checked with the change in a copy: `tests` folder 1603 passed, 1 skipped on 3.14 and 1601 passed, 3 skipped on 3.12; ruff (`src`, `tests`) and mypy clean.
- Test:      A docstring cannot be tested. The behaviour it describes is already tested in `tests/test_encoding.py` (CSV sent with `charset=latin-1`, about line 130).

## Elsewhere
### codecs.base-E1: A codec that does not return UTF-8 for a `text/` type leaks `UnicodeDecodeError`
- Verdict:   confirmed -- covered by engine.bodies-01, verified, which catches the `UnicodeDecodeError`
- Final severity: low
- Owner: engine.bodies-01
- Module:    engine.bodies
- Severity:  low
- Problem:   `encode_body` promises `RequestEncodingError`, but catches only `UnicodeEncodeError` (line 74). `content.decode("utf-8")` at line 66 raises `UnicodeDecodeError`, so a caller's `except EndpointError` misses it. Only a hand-written codec can cause this.
- Evidence:  The script in codecs.base-01, second call: `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3: invalid continuation byte`.

### codecs.base-E2: `CODECS` values are not checked when the client is made
- Verdict:   confirmed -- the codec class is accepted today; clients.checks-02 refuses it when the client is made (its test run here)
- Final severity: low
- Owner: clients.checks-02
- Module:    clients.checks (called from `clients/base.py` lines 157-160)
- Severity:  low
- Problem:   `CODECS = {"text/csv": CSVCodec}` (the class, not an instance) builds a client. The first call then raises a raw `AttributeError` or `TypeError`. `adapter=` and `auth=` given as a class raise `ConfigurationError` at once (`check_adapter`, `check_auth`). I-015 fixed those and the `CODECS` key case, but not the values. `isinstance(CSVCodec, Codec)` is `True`, so a check must test `isinstance(codec, type)` first, as `check_adapter` does.
- Evidence:  

      class Api(Client):
          HOST = "https://api.test"
          CODECS = {"text/csv": CSVCodec}

      t = MockTransport([Route("GET", "/x", content=b"a\n1\n",
                               headers={"Content-Type": "text/csv"})])
      Api(transport=t)                                # <Api https://api.test open>
      Api(transport=t).request("GET", "/x", dict)     # AttributeError: 'NoneType' object has no attribute 'decode'
      # sending [{"a": 1}] as text/csv                # TypeError: CSVCodec.encode() missing 1 required positional argument: 'value'

### codecs.base-E3: `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError`
- Verdict:   confirmed -- both halves reproduced
- Final severity: low
- Owner: codecs.csv_codec-05 (CSV), codecs.form_codec-03 (form)
- Module:    codecs.csv_codec (and `codecs.form_codec`)
- Severity:  low
- Problem:   The protocol says `encode` raises `RequestEncodingError` for a value the format cannot carry. Both public codecs raise `UnicodeEncodeError` for a lone surrogate. CSV encodes to UTF-8 outside its `try` (line 59); form calls `urlencode` outside its `try`. Calls through a client are not affected, because `encode_body` converts it. Only direct use of the codec sees it.
- Evidence:  Run on 3.12 and 3.14:

      CSVCodec().encode([{"a": "\ud800"}])   # UnicodeEncodeError
      FormCodec().encode({"a": "\ud800"})    # UnicodeEncodeError

### codecs.base-E4: `CSVCodec.decode` gives `None` for a missing cell, though every value is said to be text
- Verdict:   confirmed -- reproduced; raised to medium in the owning finding
- Final severity: medium
- Owner: codecs.csv_codec-02
- Module:    codecs.csv_codec
- Severity:  low
- Problem:   The docstring says "Return the rows, every value still text". A row shorter than the header gets `None` (the `csv.DictReader` default `restval`). A longer row is refused, a shorter one is not. A model field typed `str` then meets `None`.
- Evidence:  `CSVCodec().decode(b"a,b\n1\n")` returns `[{'a': '1', 'b': None}]` on 3.12 and 3.14.

### codecs.base-E5: `FormCodec.decode` silently replaces bad percent-encoded bytes
- Verdict:   confirmed -- reproduced on 3.12 and 3.14
- Final severity: low
- Owner: codecs.form_codec-02
- Module:    codecs.form_codec
- Severity:  low
- Problem:   The protocol says `decode` raises `ResponseDecodingError` if the content is not valid. `parse_qsl` is called with its default `errors="replace"`, so a percent-encoded byte that is not UTF-8 becomes U+FFFD with no error. The `charset` argument does not reach these bytes either. The body as a whole is checked, the escaped bytes are not.
- Evidence:  `FormCodec().decode(b"a=%E9", "latin-1")` returns `{'a': '\ufffd'}` on 3.12 and 3.14. Python documents the default: https://docs.python.org/3.12/library/urllib.parse.html#urllib.parse.parse_qsl

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 13 | Drop `@runtime_checkable` | full `tests`, mypy | survived | Does not matter: nothing in the library, tests or docs calls `isinstance(x, Codec)`. |
| 2 | 13-14 | Drop `@runtime_checkable` and the `Protocol` base | full `tests`, mypy | caught (`test_public_interface`; mypy 9 errors) | Covered |
| 3 | 14 | Drop the `Protocol` base only, keep the decorator | full `tests`, mypy | does not import | Not counted |
| 4 | 17-26 | Remove `decode` | full `tests`, mypy | caught (`test_public_interface`; mypy errors) | Covered |
| 5 | 27-35 | Remove `encode` | full `tests`, mypy | caught (`test_public_interface`; mypy errors) | Covered |
| 6 | 17 | `charset` loses its default | full `tests`, mypy | caught (`test_public_interface`) | Covered |
| 7 | 17 | Rename `content` to `data` | full `tests`, mypy | caught (`test_public_interface`) | Covered |
| 8 | 27 | `encode` returns `str` | full `tests`, mypy | caught (`test_public_interface`; mypy errors) | Covered |
| 9 | 8-10 | Empty `__all__` | full `tests`, mypy | survived | Does not matter: `codecs/__init__.py` imports `Codec` by name. |

The unmutated copy passed (1603 passed, 1 skipped). A copy that raised on import of this module failed the run, so the tests used the copy.

## Considered and kept
- `runtime_checkable` with no caller in the library. `Codec` is public and the other protocols (`ResponseAdapter`, `Auth`, `Cache`, transports) are marked the same way.
- `encode` takes no `charset` while `decode` does. The engine re-encodes `text/` bodies itself, so a codec does not need it. Other media types (XML, form) set their own encoding.
- `encode` is required even for a read-only format. `XMLCodec` satisfies it by raising `RequestEncodingError`, which the docstring allows.
- `decode` of an error body is wrapped in `except Exception` (`engine/failures.py` line 72), so a codec that breaks the `ResponseDecodingError` promise cannot hide a status error. On a success body a custom codec's own error passes through, as the protocol makes it the codec's duty.
- `Any` imported under `TYPE_CHECKING` beside a runtime `typing` import. It is the convention across the package.

## Unproven
None.
