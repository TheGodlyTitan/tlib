# codecs.xml_builder
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

## codecs.xml_builder-01: The `doctype` docstring says entities are not expanded, but they are
- Verdict:   revised -- the docstring is wrong (time grows with the expansion on 3.12 Expat 2.7.1 and 3.14 Expat 2.7.3); the correction must say what an older Expat does
- Final severity: low
- Correction: "Expat's own limit" hides the version. Say:
  ```python
  """Raise for any ``<!DOCTYPE``.

  Expat reads on through what it was given before the error comes out,
  so declared entities are still expanded. Only Expat's own limit
  (2.4.1 and newer) bounds that.
  """
  ```
  With an older, unpatched system Expat, a body under 1 KB could expand without limit although it is refused. The Python docs (3.12, `xml`, footnote 1) say 2.4.1 and newer is not vulnerable and that system libraries may be older. Red Hat ships a fix for CVE-2013-0340 in its patched 2.2.10, so a version number alone does not show the gap. No unprotected Expat could be tried. It stays low: it needs such a build and a hostile server.
- Decision: Is the docstring enough, or should `XMLCodec.decode` stop at the DOCTYPE itself (a `pyexpat` first pass, about 11-15 µs a response by codecs.xml_codec, refused in 0.02 ms here), so the protection does not depend on the system Expat?
- Where:     `StrictTreeBuilder.doctype`, line 16
- Type:      contract
- Severity:  low
- Problem:   The docstring says it raises "before its entities are expanded". Raising from a `TreeBuilder` target does not stop Expat. Expat reads on through what it was fed, expands the entities, and only then does the error come out. A 381-byte body costs about 80 ms. The same body refused by `pyexpat` costs 0.02 ms. A maintainer would believe this class blocks expansion, when the block is Expat's own limit (2.4.1 and newer). The Python docs say a system Expat may be older: https://docs.python.org/3.12/library/xml.html#xml-security. No older Expat was tried here. No handler of ours receives the expanded text, and the caller still gets the right error, so this is low.
- Evidence:  The time grows with the size of the expansion, although the document is always refused. A parser that stops would take the same time for each row.
  ```python
  import time
  from xml.parsers import expat
  from xml.etree import ElementTree
  from endpoint.codecs.xml_builder import StrictTreeBuilder

  def laughs(n):
      d = '<!DOCTYPE r [<!ENTITY a0 "aaaaaaaaaa">' + "".join(
          f'<!ENTITY a{i} "' + f"&a{i-1};"*10 + '">' for i in range(1, n+1)) + ']>'
      return (d + "<r>&a%d;</r>" % n).encode()

  def t(f):
      s = time.perf_counter()
      try: f(); r = "ok"
      except BaseException as e: r = type(e).__name__
      return f"{1000*(time.perf_counter()-s):8.2f} ms {r}"

  def etree(doc):
      ElementTree.fromstring(doc, parser=ElementTree.XMLParser(target=StrictTreeBuilder()))

  class Stop(Exception): pass
  def pyexp(doc):
      p = expat.ParserCreate()
      def h(*a): raise Stop
      p.StartDoctypeDeclHandler = h
      p.Parse(doc, True)

  for n in (1, 3, 4, 5, 6, 9):
      d = laughs(n)
      print(f"a{n} ({len(d)} B) etree {t(lambda: etree(d))} | pyexpat {t(lambda: pyexp(d))}")
  ```
  Output on 3.12.10 (Expat 2.7.1). 3.14.3 (Expat 2.7.3) gives the same shape.
  ```
  a1 (106 B) etree     0.09 ms ResponseDecodingError | pyexpat     0.02 ms Stop
  a3 (216 B) etree     0.16 ms ResponseDecodingError | pyexpat     0.01 ms Stop
  a4 (271 B) etree     1.44 ms ResponseDecodingError | pyexpat     0.01 ms Stop
  a5 (326 B) etree    14.10 ms ResponseDecodingError | pyexpat     0.02 ms Stop
  a6 (381 B) etree    86.57 ms ResponseDecodingError | pyexpat     0.02 ms Stop
  a9 (546 B) etree    82.67 ms ResponseDecodingError | pyexpat     0.02 ms Stop
  ```
  (a9 is no slower than a6 because Expat's amplification limit ends it.)
- Fix:       Correct the docstring.
  ```python
          """Raise for any ``<!DOCTYPE``.

          Expat reads on through what it was fed before the error comes out, so
          declared entities are still expanded, up to Expat's own limit.
          """
  ```
  Tested alone in a copy: `tests` 1603 passed, 1 skipped; ruff and mypy pass.
- Trade-off: No behaviour or public API change (docstring only). The wasted work stays. Stopping it is a different change, in `XMLCodec.decode`: for example a first pass with `pyexpat` that raises at the DOCTYPE and stops at the first element. It would add work to every XML response, so it is not proposed. That pass was not built or tested in the codec.
- Test:      None needed for a docstring.

## codecs.xml_builder-02: No test refuses a DOCTYPE without an internal subset
- Verdict:   confirmed -- mutation 7; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `StrictTreeBuilder.doctype`, lines 15-19; `tests/test_formats.py` `test_a_document_type_is_refused`
- Type:      test
- Severity:  low
- Problem:   `docs/guides/models.md` says `XMLCodec` refuses any document with a `DOCTYPE`. Every test document declares entities inside the DOCTYPE, so `system` and `pubid` are always `None`. A change that refuses only those passes the whole suite, and `<!DOCTYPE r SYSTEM "r.dtd"><r/>` is then accepted.
- Evidence:  Mutation 7 survives: 1603 passed, 1 skipped. With it, `XMLCodec().decode(b'<!DOCTYPE r SYSTEM "r.dtd"><r/>')` returns `''`. The unchanged module raises `ResponseDecodingError`.
- Fix:       Add an external document type to the existing loop.
  ```python
      external = b'<!DOCTYPE r SYSTEM "r.dtd"><r/>'
      for content in (bomb, bomb.decode().encode("utf-16"), external):
  ```
  Tested alone in a copy: `tests` 1603 passed, 1 skipped; ruff and mypy pass. With mutation 7 applied, it fails.
- Trade-off: None. Test only; checked by the runs above.
- Test:      The fix is the test.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | Unmutated copy | `tests` | 1603 passed, 1 skipped | Baseline |
| 1 | 17-19 | `doctype` returns instead of raising | `tests` | caught | |
| 2 | 15 | Rename `doctype` to `doc_type` | `tests` | caught | |
| 3 | 17 | Raise `RuntimeError` | `tests` | caught | |
| 4 | 17 | Raise `ValueError` | `tests` | survived | `XMLCodec.decode` wraps it in `ResponseDecodingError`. Only the message prefix and `__cause__` differ |
| 5 | 18 | Drop the name from the message | `tests` | survived | Message wording only |
| 6 | 17 | Raise only when `system` is not `None` | `tests` | caught | |
| 7 | 17 | Raise only when `pubid` and `system` are `None` | `tests` | survived | codecs.xml_builder-02 |
| 8 | 17 | Raise only when the name is `r` or `a` | `tests` | survived | Contrived. The tests use only these names; no real change would filter on them |
| 9 | 15-19 | Store the name and raise in `close()` | `tests` | survived | Callers see the same error for well-formed documents, and expansion already happens today (-01) |
| 10 | 12 | Base class `object` instead of `TreeBuilder` | `tests` | caught | |

## Considered and kept
- A whole module for one small class. The owner wants one class per module.
- Refusing every DOCTYPE, even a harmless one such as XHTML's. It is documented in `docs/guides/models.md`, and it is the simple safe rule.
- The builder raises `ResponseDecodingError` itself, so it knows it reads a response. Its only caller is `XMLCodec.decode`, and that error is not caught and re-wrapped there.
- A forced charset (UTF-16 body, `encoding=` set from the header) does not get past the check: `doctype` is called on the decoded text, and the UTF-16 case is tested.
- A document that is broken after its DOCTYPE still reports the DOCTYPE error, not `ParseError` (checked with `<!DOCTYPE a><a><`).

## Unproven
- With a system Expat older than 2.4.1, the expansion in -01 would have no limit. Running the script against such a build would settle it. Both interpreters here have 2.7.x.
