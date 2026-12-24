# codecs.csv_codec
Verdict: needs work
Verified: 2026-12-23, 8 confirmed, 0 revised, 0 rejected

All evidence was run with `PYTHONPATH=<snapshot>/src` on Python 3.14 and 3.12, with the same output. Line numbers are in `codecs/csv_codec.py`. Scripts below share this header:

    from dataclasses import dataclass
    from endpoint import CSVCodec, FormCodec, Client
    from endpoint.testing import MockTransport, Route

    c = CSVCodec()

    class Api(Client):
        HOST = "https://api.test"

    def send(body):
        api = Api(transport=MockTransport([Route("POST", "/x", content=b"")]))
        api.request("POST", "/x", None, body=body, media_type="text/csv")
        return api.transport.last.content

## codecs.csv_codec-01: A cell with no text form is sent as its Python `repr`
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; a list field of a typed body reaches a CSV cell as its repr, unlike the query-side faults, whose declared types refuse it; the fix alone passes
- Final severity: medium
- Correction: Family of I-005: no shared change covers this and the query findings. They share `query_scalar` already; this is a separate code site. The boolean casing alone would not earn medium (no API was found that refuses `True`); the lists and mappings do. Fixes -01, -03, -04 and -05 touch the same lines; the combined form is in the batch run.
- Decision: Should CSV write `true`/`false` and refuse lists, as queries and forms do? It changes what is sent.
- Where:     `CSVCodec.encode`, lines 49-59
- Type:      bug
- Severity:  medium
- Problem:   Lists, mappings, sets and bytes go on the wire as Python text, with no error. Booleans are written `True` and `False`, while a query and a form write `true` and `false`. This is the fault of I-005, which was fixed for paths, queries, headers and forms but not for CSV. The decision "a value with no text form is refused instead of sent as its Python repr" is not applied here. Anyone who uploads CSV meets it, for example a client for a CSV ingest API such as Salesforce Bulk API 2.0 (its handling of these values was not checked).
- Evidence:  

      send([{"on": True, "tags": ["a"]}])
      # b"on,tags\r\nTrue,['a']\r\n"
      c.encode([{"on": True, "tags": ["a", "b"], "meta": {"k": None}, "raw": b"x"}])
      # b'on,tags,meta,raw\r\nTrue,"[\'a\', \'b\']",{\'k\': None},b\'x\'\r\n'
      FormCodec().encode({"on": True})
      # b'on=true'

- Fix:       Write each cell with the function queries and forms use.

      from endpoint.errors import (
          RequestValidationError,
          ResponseDecodingError,
          RequestEncodingError,
      )
      from endpoint.messages import (
          query_scalar,
          decode_text,
      )

      def cell_text(value: object) -> str:
          """Return one cell as its text, `None` as an empty cell."""
          return "" if value is None else query_scalar(value)

      # in encode
      writer.writerows(
          {name: cell_text(item) for name, item in row.items()}
          for row in rows
      )
      ...
      except (
          AttributeError, TypeError, ValueError, csv.Error,
          RequestValidationError,
      ) as exc:

  Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: Changes what is sent and refused. Booleans become `true`/`false`; an API that expects `True` would break. Lists, mappings, sets, bytes and classes now raise `RequestEncodingError`. The message ends "or set encoder= on its marker", which does not apply to a body (`FormCodec` says the same). Direct use of the codec also changes: an `Enum` is written as its value (`E.A` before), a `datetime` with `T`, and a `str` subclass through its own `__str__`. Calls through a client only see the boolean, list and mapping changes. `[[1, 2]]` still raises, and the message names `items` where it named `keys`. `None`, numbers, `Decimal` and text are unchanged. Encoding 10,000 rows of 5 cells went from 23 ms to 46 ms (3.12: 21 to 39).
- Test:      `assert c.encode([{"a": True, "b": None}]) == b"a,b\r\ntrue,\r\n"`, and `c.encode([{"a": [1]}])` raises `RequestEncodingError`. Fails today, passes with the fix.

## codecs.csv_codec-02: A short row gives `None`, though every value is said to be text
- Verdict:   confirmed -- reproduced, including `None` in a `str` field; the docstring says every value is still text, and the FRED example reads CSV as `list[dict[str, str]]`; the fix alone passes
- Final severity: medium
- Decision: Refuse a short row, or keep `None` and say so in the docstring and guide? Refusing breaks an API that drops trailing empty cells or adds a footer line.
- Where:     `CSVCodec.decode`, lines 24-47
- Type:      bug
- Severity:  medium
- Problem:   This is Elsewhere entry codecs.base-E4, confirmed. A row with fewer cells than the header gets `None` (the `csv.DictReader` default `restval`). A longer row is refused. The docstring says "every value still text", and `docs/guides/models.md` says CSV values are text. The default `StdlibAdapter` does not check simple types, so `None` lands in a field typed `str` with no error. A footer line such as `Total`, or a cut-off last line, is read as data. The FRED example types these rows `list[dict[str, str]]`. I-041 handled only longer rows.
- Evidence:  

      c.decode(b"a,b\n1\n")            # [{'a': '1', 'b': None}]

      @dataclass
      class Out:
          a: str
          b: str

      api = Api(transport=MockTransport([Route(
          "GET", "/x", content=b"a,b\n1,2\n3\n",
          headers={"content-type": "text/csv"})]))
      api.request("GET", "/x", list[Out])
      # [Out(a='1', b='2'), Out(a='3', b=None)]

- Fix:       Refuse it, as a longer row is refused. Add inside the existing loop:

      if None in row.values():
          raise ResponseDecodingError(
              f"CSV row {number} has fewer cells than the header",
          )

  Add "or fewer" to the `Raises` text, and change `docs/guides/models.md` line 38 to "A CSV row longer or shorter than its header is refused." Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: Public behaviour changes, so this needs the owner's decision. An API that leaves off trailing empty cells, or adds a footer line, now raises, and there is no option to read it. Blank lines are still skipped. 10,000 rows: 18 ms to 20 ms. The other choice is to keep `None` and only say so in the docstring and the guide.
- Test:      `c.decode(b"a,b\n1\n")` raises `ResponseDecodingError`. Fails today, passes with the fix.

## codecs.csv_codec-03: A list of models fails when the first one leaves out an optional field
- Verdict:   confirmed -- both orders rerun on 3.12 and 3.14: one works, one fails, for an ordinary optional field; the fix alone passes
- Final severity: medium
- Where:     `CSVCodec.encode`, line 55
- Type:      bug
- Severity:  medium
- Problem:   The header is the first row's keys. A model leaves a `None` field out when it is dumped, so two objects of one class have different keys. The call then fails or works depending on the order of the list. The error names a field the caller did set correctly.
- Evidence:  

      @dataclass
      class Row:
          id: str
          note: str | None = None

      send([Row("1", "hi"), Row("2")])   # b'id,note\r\n1,hi\r\n2,\r\n'
      send([Row("1"), Row("2", "hi")])
      # RequestEncodingError: cannot write CSV: dict contains fields not in fieldnames: 'note'

- Fix:       Head the file with every row's keys, in the order first seen.

      writer = csv.DictWriter(buffer, fieldnames=list(
          dict.fromkeys(name for row in rows for name in row),
      ))

  Docstring: "Return a list of mappings as CSV, headed by all of their keys." Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: A later row with a new key is no longer refused; it adds a column. So a misspelled key in a plain dictionary is now sent. A field missing from the first row moves to a later column (it is still named in the header). Output is unchanged for rows that work today. 10,000 rows: 23 ms to 28 ms.
- Test:      `c.encode([{"a": 1}, {"a": 2, "b": 3}]) == b"a,b\r\n1,\r\n2,3\r\n"`. Fails today, passes with the fix.

## codecs.csv_codec-04: A body that is not a list gives a confusing error, or an empty body
- Verdict:   confirmed -- all five inputs rerun; the fix alone passes
- Final severity: low
- Where:     `CSVCodec.encode`, lines 51-53
- Type:      contract
- Severity:  low
- Problem:   One mapping or one string is iterated as if it were the rows. The error then says `'str' object has no attribute 'keys'`. `{}`, `""` and `b""` are sent as an empty body with no error. `FormCodec` names the wrong type clearly.
- Evidence:  

      c.encode({"a": "1"})   # RequestEncodingError: cannot write CSV: 'str' object has no attribute 'keys'
      c.encode("a,b\r\n")    # the same
      c.encode({})           # b''
      c.encode("")           # b''

- Fix:       

      from collections.abc import Mapping
      ...
      if isinstance(value, (Mapping, str, bytes)):
          raise RequestEncodingError(
              f"a CSV body must be a list of mappings, "
              f"got {type(value).__name__}",
          )

  Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: `{}`, `""` and `b""` now raise instead of sending an empty body. Other iterables, including generators, still work.
- Test:      `{}`, `""` and `{"a": 1}` raise `RequestEncodingError` matching "list of mappings". Fails today, passes with the fix.

## codecs.csv_codec-05: A lone surrogate escapes as `UnicodeEncodeError`
- Verdict:   confirmed -- reproduced; only direct use of the codec sees it; the fix alone passes
- Final severity: low
- Where:     `CSVCodec.encode`, line 59
- Type:      contract
- Severity:  low
- Problem:   This is the `CSVCodec` half of Elsewhere entry codecs.base-E3, confirmed. The `Codec` protocol promises `RequestEncodingError`, but the UTF-8 step is outside the `try`. Calls through a client are not affected, because `encode_body` converts the error. Only direct use of the codec sees it.
- Evidence:  

      c.encode([{"a": "\ud800"}])
      # UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800' in position 3: surrogates not allowed

- Fix:       Move the encoding into the `try`; `ValueError` already covers it.

          writer.writerows(rows)
          content = buffer.getvalue().encode("utf-8")
      except ...
      return content

  Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: A direct caller that catches `UnicodeEncodeError` now gets `RequestEncodingError`. Through a client the class is the same and the message starts "cannot write CSV:". Valid text is unchanged.
- Test:      `c.encode([{"a": "\ud800"}])` raises `RequestEncodingError`. Fails today, passes with the fix.

## codecs.csv_codec-06: A column named twice silently loses its first values
- Verdict:   confirmed -- reproduced; the fix alone passes
- Final severity: low
- Where:     `CSVCodec.decode`, line 36
- Type:      bug
- Severity:  low
- Problem:   `csv.DictReader` keeps only the last cell for a repeated header name. The data is lost with no error. No example client meets it.
- Evidence:  

      c.decode(b"id,n,n\n1,x,y\n")   # [{'id': '1', 'n': 'y'}]

- Fix:       

      reader = csv.DictReader(io.StringIO(text, newline=""))
      names  = [name for name in reader.fieldnames or () if name]
      rows   = list(reader)
      ...
      # after the try
      if len(names) != len(set(names)):
          raise ResponseDecodingError("CSV header names a column twice")

  Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: A file with a repeated name now raises, even with no rows or equal values. Repeated empty names are still accepted, so that trailing commas in a header keep working; data under them is still lost (`b"a,,\n1,2,3\n"` gives `{'a': '1', '': '3'}`). No measurable cost on 10,000 rows.
- Test:      `c.decode(b"a,a\n1,2\n")` raises `ResponseDecodingError`. Fails today, passes with the fix.

## codecs.csv_codec-07: A quote that is never closed swallows the rest of the file
- Verdict:   confirmed -- reproduced; `strict=True` alone passes
- Final severity: low
- Where:     `CSVCodec.decode`, line 36
- Type:      bug
- Severity:  low
- Problem:   The reader is lenient by default. One stray opening quote turns all the following rows into one cell, with no error. No example client meets it.
- Evidence:  

      c.decode(b'a,b\n1,"x\n2,y\n3,z\n')   # [{'a': '1', 'b': 'x\n2,y\n3,z\n'}]

  `Dialect.strict`: raise `Error` on bad CSV input, default `False` (https://docs.python.org/3.12/library/csv.html#csv.Dialect.strict).
- Fix:       

      rows = list(csv.DictReader(io.StringIO(text, newline=""), strict=True))

  Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.
- Trade-off: Text after a closing quote now raises: `"x"y` was read as `xy`, and `"x" ,1` as `x ` and `1`. A quote inside an unquoted cell (`5" pipe`) is still accepted. `b'"a\n'` raises instead of giving `[]`. No measurable cost on 10,000 rows.
- Test:      `c.decode(b'a,b\n1,"x\n2,y\n')` raises `ResponseDecodingError`. Fails today, passes with the fix.

## codecs.csv_codec-08: Tests miss a long row after the first, and a list row
- Verdict:   confirmed -- mutations 8 and 14; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `tests/` for lines 42-46 and 58
- Type:      test
- Severity:  low
- Problem:   Checking only the first row for extra cells passes the whole suite. So does removing `AttributeError` from `encode`, which lets `[[1]]` raise a raw error.
- Evidence:  Mutations 8 and 14 below survived.
- Fix:       

      def test_a_long_row_is_refused_wherever_it_is():
          with pytest.raises(ResponseDecodingError, match="more cells"):
              CSVCodec().decode(b"a\n1\n1,2\n")

  and add `[[1]]` to the parameters of `test_rows_that_are_not_mappings_are_an_encoding_error` in `tests/test_failures.py`.
- Trade-off: None: tests only. Both checks pass on the unchanged module and fail on mutants 8 and 14 respectively.
- Test:      The fix is the test.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 35 | Ignore `charset` | `tests` with `-x` | caught | Covered |
| 2 | 35 | Plain `content.decode()`, so the BOM is kept | `tests` with `-x` | caught | Covered |
| 3 | 37 | `StringIO(text)` without `newline=""` | full `tests` | survived | Does not matter: equivalent. `StringIO` defaults to `newline="\n"`, which translates nothing. |
| 3b | 37 | `StringIO(text, newline=None)` | `tests` with `-x` | caught | Covered |
| 4 | 39 | `csv.Error` not caught in `decode` | `tests` with `-x` | caught | Covered |
| 5 | 43 | Long row not refused | `tests` with `-x` | caught | Covered |
| 6 | 44 | Drop the `None` key instead of refusing | `tests` with `-x` | caught | Covered |
| 7 | 42 | Row numbers start at 0 | full `tests` | survived | Does not matter: only the number in an error message. |
| 8 | 42 | Only the first row checked | full `tests` | survived | codecs.csv_codec-08 |
| 9 | 53-54 | No special case for an empty list | `tests` with `-x` | caught | Covered |
| 10 | 56 | No header written | `tests` with `-x` | caught | Covered |
| 11 | 55 | `extrasaction="ignore"` | full `tests` | survived | codecs.csv_codec-03, which defines what extra keys do and tests it. |
| 12 | 55 | Header taken from the last row | full `tests` | survived | codecs.csv_codec-03 |
| 13 | 52 | `rows = value`, no `list()` | full `tests` | survived | Does not matter: only a generator passed straight to the codec is affected. The docstring asks for a list, and a client always passes JSON values. |
| 14 | 58 | `AttributeError` not caught | full `tests` | survived | codecs.csv_codec-08 |
| 15 | 58 | `TypeError` not caught | `tests` with `-x` | caught | Covered |
| 16 | 58 | `ValueError` not caught | full `tests` | survived | codecs.csv_codec-05: its test covers `ValueError`. |
| 17 | 58 | `csv.Error` not caught in `encode` | full `tests` | survived | Does not matter: no input was found that makes the default writer raise it. It was added on purpose (I-041). |
| 18 | 61 | Encode as latin-1 | `tests` with `-x` | caught | Covered |
| 19 | 61 | Encode as UTF-8 with a BOM | `tests` with `-x` | caught | Covered |
| 20 | 55 | LF line ends | `tests` with `-x` | caught | Covered |
| 21 | 55 | `;` delimiter on write | `tests` with `-x` | caught | Covered |
| 22 | 50 | `newline=None` on the write buffer | `tests` with `-x` | caught | Covered |

The unmutated copy passed (1603 passed, 1 skipped). A copy that raised on import of this module failed the run, so the tests used the copy. A surviving mutant ran the whole `tests` folder to the end.

## Considered and kept
- codecs.base-E3 and codecs.base-E4 are both confirmed: see -05 and -02.
- Fields over 131,072 characters raise `ResponseDecodingError`. The limit is global in `csv`, and I-041 decided not to change it.
- A row that lacks a header key is written as an empty cell. Sparse rows are normal, and models leave `None` fields out.
- `encode` always writes UTF-8. The client re-encodes `text/` bodies in the charset the label names.
- Blank lines are skipped on reading (`csv.DictReader`). The writer writes a lone empty cell as `""`, so its own output reads back.
- No protection against spreadsheet formulas in cells. This is a wire format for APIs, and changing values would corrupt data.

## Unproven
- A blank line before the header makes `decode(b"\na\n1\n")` raise "row 1 has more cells than the header", which misleads. It would matter if a real API sends a leading blank line; none is known.
