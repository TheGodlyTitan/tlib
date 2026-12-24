# codecs.registry
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## codecs.registry-01: No test in `tests` checks the order of the codec lookup
- Verdict:   confirmed -- mutations 9 and 11; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `find_codec`, lines 44-48
- Type:      test
- Severity:  low
- Problem:   The docstring promises that an exact match wins over a suffix. No test in `tests` checks it. A change that lets `+xml` win passes all of `tests`. A user who registers `application/atom+xml` with named lists would then get the plain `+xml` codec. No test anywhere checks that the last `+` marks the suffix.
- Evidence:  Mutations 9 and 11 below survive the full `tests` folder (1603 passed, 1 skipped). In `examples`, one NWS test catches mutation 9 and none catches mutation 11. `examples/nws/client.py` line 140 is the real caller that relies on the order: `CODECS = {ATOM: XMLCodec(lists=("entry",))}`. Endpoint's own tests are meant to prove the package without the examples.
- Fix:       Add to `tests/test_codecs.py` (the current code is right):
  ```python
  from endpoint.codecs import (
      DEFAULT_CODECS,
      find_codec,
  )


  def test_a_media_type_is_looked_up_exactly_then_by_its_last_suffix():
      own, family = XMLCodec(lists=("entry",)), XMLCodec()
      codecs      = {"application/atom+xml": own, "+xml": family}
      assert find_codec(codecs, "application/atom+xml") is own
      assert find_codec(codecs, "application/a+b+xml")  is family
  ```
  `DEFAULT_CODECS` in this import is only used by codecs.registry-02. Leave it out if this fix goes in alone.
- Trade-off: None for users, as only a test is added. Checked: tried in a copy with the test of -02. Full `tests` gave 1606 passed, 1 skipped. ruff and mypy were clean.
- Test:      The test above. It fails on mutation 9 and on mutation 11.

## codecs.registry-02: Nothing in `tests` checks that `application/csv` has a codec
- Verdict:   confirmed -- mutation 4; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `DEFAULT_CODECS`, line 26
- Type:      test
- Severity:  low
- Problem:   `docs/guides/models.md` line 35 lists `application/csv` beside `text/csv`. Removing the entry passes all of `tests`. A CSV reply with that label would then go to the model adapter.
- Evidence:  Mutation 4 below survives the full `tests` folder (1603 passed, 1 skipped). Two tests in `examples` catch it.
- Fix:       Add to `tests/test_codecs.py`. It needs `DEFAULT_CODECS` and `find_codec` from `endpoint.codecs` (the import shown in codecs.registry-01):
  ```python
  @pytest.mark.parametrize("media", ["text/csv", "application/csv"])
  def test_both_csv_types_have_a_codec(media):
      assert isinstance(find_codec(DEFAULT_CODECS, media), CSVCodec)
  ```
- Trade-off: None for users, as only a test is added. Checked: tried in a copy with the test of -01. Full `tests` gave 1606 passed, 1 skipped. ruff and mypy were clean.
- Test:      The test above. It fails on mutation 4.

## Elsewhere
### codecs.registry-E1: A `CODECS` key with a parameter is never matched, with no error
- Verdict:   confirmed -- covered by clients.base-01, which uses `bare_media` as suggested
- Final severity: low
- Owner: clients.base-01
- Module:    clients.base (lines 157-160; the check could also live in clients.checks)
- Severity:  low
- Problem:   Keys are lowercased but their parameters are kept. Every lookup passes a bare media type (`bare_media` in `engine/bodies.py`, `Response.media_type` elsewhere). So a key such as `application/atom+xml; charset=utf-8` is never used, and the `+xml` default reads the body instead. Elsewhere in Endpoint, media type parameters are not compared, so a user may expect them to be ignored here too. A likely fix is `bare_media(media)` in place of `media.lower()` (not tested).
- Evidence:  Script, run with `PYTHONPATH=snapshot/src`. It builds the mapping the way the client does for a lower-case key:
  ```python
  from endpoint.codecs import DEFAULT_CODECS, find_codec, XMLCodec
  mine   = XMLCodec(lists=("entry",))
  codecs = {**DEFAULT_CODECS, "application/atom+xml; charset=utf-8": mine}
  print("parameter key used:", find_codec(codecs, "application/atom+xml") is mine)
  ```
  Output: `parameter key used: False`

## Mutations
The unmutated copy passed first: 1603 passed, 1 skipped. All runs used the full `tests` folder on Python 3.14.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | 33 | `raise RuntimeError` before `find_codec` (setup check) | `tests` | caught (import error) | Shows the copy is the code under test |
| 1 | 23 | Drop `application/xml` | `tests` | caught (1 failed) | |
| 2 | 24 | Drop `text/xml` | `tests` | caught (6 failed) | |
| 3 | 25 | Drop `+xml` | `tests` | caught (1 failed) | |
| 4 | 26 | Drop `application/csv` | `tests`, `examples` | survived in `tests`; caught by `examples` (2 failed) | codecs.registry-02 |
| 5 | 27 | Drop `text/csv` | `tests` | caught (2 failed) | |
| 6 | 28 | Drop `FORM_MEDIA` | `tests` | caught (4 failed) | |
| 7 | 42-43 | Remove the `media is None` guard | `tests` | caught (15 failed) | |
| 8 | 44 | Exact match never used | `tests` | caught (15 failed) | |
| 9 | 44 | A registered suffix wins over an exact match | `tests`, `examples` | survived in `tests`; caught by `examples` (1 failed) | codecs.registry-01 |
| 10 | 48 | No suffix fallback | `tests` | caught (1 failed) | |
| 11 | 47 | First `+` instead of last (`partition`) | `tests`, `examples` | survived | codecs.registry-01 |
| 12 | 45 | Drop `or "+" not in media` | `tests` | survived | Does not matter. Without a `+`, the key looked up is `+type/subtype`, which no one registers. Same result in any real use |
| 13 | 45 | `exact is not None` to `exact` | `tests` | survived | Does not matter. Codecs are objects that are true, so the result is the same |

## Considered and kept
- An override of `application/xml` does not reach `text/xml` or `+xml`. Each key is its own entry, the guide says `CODECS` adds to the built-in ones, and `examples/fred/client.py` registers both XML types on purpose.
- Three `XMLCodec()` and two `CSVCodec()` instances, shared by all clients. The built-in codecs keep no state between calls. Using one instance per class would gain nothing.
- `DEFAULT_CODECS` is a plain dict, also handed out as the default of `Runtime.codecs`. Its type is `Mapping`, the client copies it before adding its own entries, and no code writes to it.
- The docstring says `None` means "use the adapter". That is true on the response path (`engine/responses.py`). The request and error paths treat `None` in their own way, which is their choice.
- No `+csv` or `+form` family. Only `+xml` and `+json` are in common use, and `+json` goes to the adapter by design.

## Unproven
None.
