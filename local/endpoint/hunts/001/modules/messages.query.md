# Module: messages.query

- Stage: verified
- File: endpoint/src/endpoint/messages/query.py

## messages.query-01: An enum flag is sent as its separate bits, dropped, or fails

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/query.py:135-142`. `is_collection`, lines 135-142
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A `Flag` or `IntFlag` member has `__iter__`, `__len__` and `__contains__`, so `is_collection` takes it for a collection. `docs/operations.md` promises "enum members as their value", and `query_scalar` says the same. In a query, `READ|WRITE` (3) goes out as `perms=1&perms=2`, and an empty flag (0) is left out, both with no error. In a multipart body a flag is refused as "a list inside a list". In `FormCodec.encode` called directly it ends in `RecursionError`. A path and a header send `3` correctly. Low only because no example client sends a flag; for one that does, the data sent is wrong. This is a regression from the fix for I-005: before it, only list, tuple, set and frozenset were collections.

### Evidence

Script, same output on 3.12 and 3.14:

      from enum import IntFlag
      from typing import Annotated, Any
      from endpoint import *
      from endpoint.testing import MockTransport, Route
      class Perm(IntFlag): READ=1; WRITE=2
      class Items(Namespace[dict]):
          @operation.get("/x")
          def get(self, perms: Any=None, x_perms: Annotated[Any, Header()]=None) -> dict: ...
          @operation.get("/x/{perms}")
          def path(self, perms: Any) -> dict: ...
          @operation.post("/x")
          def upload(self, body: Annotated[Any, Body(media_type="multipart/form-data")]) -> dict: ...
      class Api(Client):
          HOST="https://api.test"
          @namespace()
          def items(self) -> Items: ...
      t=MockTransport([Route.json(m,p,{}) for m,p in (("GET","/x"),("GET","/x/3"),("POST","/x"))])
      api=Api(transport=t)
      def show(label,f):
          try: f(); c=t.last; r=(c.path, c.query, dict(c.headers).get("x-perms"))
          except BaseException as e: r=f"{type(e).__name__}: {e}"
          print(label,"->",r)
      RW=Perm.READ|Perm.WRITE
      show("query READ|WRITE",lambda:api.items.get(RW))
      show("query 0",lambda:api.items.get(Perm(0)))
      show("path",lambda:api.items.path(RW))
      show("header",lambda:api.items.get(None,RW))
      show("multipart READ",lambda:api.items.upload({"perms":Perm.READ}))
      show("FormCodec",lambda:FormCodec().encode({"perms":Perm.READ}))

      query READ|WRITE -> ('/x', (('perms', '1'), ('perms', '2')), None)
      query 0 -> ('/x', (), None)
      path -> ('/x/3', (), None)
      header -> ('/x', (), '3')
      multipart READ -> RequestEncodingError: multipart field 'perms' holds a list inside a list
      FormCodec -> RecursionError: maximum recursion depth exceeded

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:134-143`:

```python

def is_collection(value: object) -> TypeGuard[Iterable[object]]:
    """Return whether a value is sent as several, not as one.

    Any collection or iterator but text, bytes and a mapping.
    """
    return isinstance(value, (Collection, Iterator)) and not isinstance(
        value, (str, bytes, bytearray, memoryview, Mapping),
    )

```

### Context

- **Callers:** `is_collection` is used at `endpoint/src/endpoint/engine/bodies.py:86`, `endpoint/src/endpoint/engine/parts.py:33`, `endpoint/src/endpoint/engine/parts.py:35`, `endpoint/src/endpoint/messages/query.py:70`, `endpoint/src/endpoint/messages/query.py:94`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.query-01, then engine.requests-02, then engine.requests-01. In another order an integer flag that is sent correctly today is split into its bits.

**The verifier's correction. It wins over the first proposal below:**

The test's imports go at the top of `tests/test_encoding.py`.

**First proposal:**

Exclude `Flag`, which `IntFlag` inherits:

      from enum import StrEnum, Enum, Flag
      ...
          """Return whether a value is sent as several, not as one.

          Any collection or iterator but text, bytes, a mapping and an enum
          flag, which iterates over its bits but is one number on the wire.
          """
          return isinstance(value, (Collection, Iterator)) and not isinstance(
              value, (str, bytes, bytearray, memoryview, Mapping, Flag),
          )

  Tried alone in a copy: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

A caller who passes a flag to mean "each bit as its own parameter" must now pass `list(flag)`. About 55 other values (scalars, enums, collections, mappings) gave the same output before and after. Not `Enum` instead of `Flag`: that would also change a `class E(tuple, Enum)` member, which is sent item by item today. Speed: no difference beyond noise (about 1.3 us for an int, 26 us for a list of 50).

### Test

In `tests/test_encoding.py`; fails now, passes with the fix:

      class Access(IntFlag):
          READ  = 1
          WRITE = 2


      @pytest.mark.parametrize("flag, text", [
          (Access.READ | Access.WRITE, "3"), (Access(0), "0"),
      ])
      def test_a_flag_is_sent_as_one_number(flag, text):
          api = serve(Items)
          api.c.get(flag, flag, flag)
          sent = api.transport.last
          assert (sent.path, sent.query) == (f"/{text}", (("ids", text),))
          assert sent.headers["tag"] == text
          assert FormCodec().encode({"a": flag}) == f"a={text}".encode()
          parts = send({"a": flag}, "multipart/form-data").files
          assert parts == (("a", (None, text)),)

### Verified

confirmed -- output rerun on 3.12 and 3.14; `git show 52c65d3^` confirms the regression from the I-005 fix; the fix alone passes the suite and the test catches it

## messages.query-02: A mapping's keys are written as Python text

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/query.py:93`. `flatten_pairs`, line 93
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A mapping's values go through `query_scalar`, but its keys go through an f-string. An enum member is sent as `gte` when it is a value and as `Op.GTE` when it is a key. `True` becomes `True`, not `true`, and a `bytes` key is sent as `b'q'`. The API gets a parameter it does not know, and the caller sees no error. I-005 stopped values being sent as Python text; this is the part it missed. A `StrEnum` or plain text key is right today. A form body sent through a client is not affected, because its keys pass through JSON first. No example passes a mapping as a query value.

### Evidence

With `Items`, `api` and `show` from messages.query-01, and `class Op(str, Enum): GTE="gte"`; same on 3.12 and 3.14:

      show("enum as value",lambda:api.items.get(Op.GTE))
      show("mapping, enum key",lambda:api.items.get({Op.GTE:5}))
      show("mapping, bool key",lambda:api.items.get({True:5}))
      show("mapping, None/bytes key",lambda:api.items.get({None:5,b"q":1}))

      enum as value -> ('/x', (('perms', 'gte'),), None)
      mapping, enum key -> ('/x', (('perms[Op.GTE]', '5'),), None)
      mapping, bool key -> ('/x', (('perms[True]', '5'),), None)
      mapping, None/bytes key -> ('/x', (('perms[None]', '5'), ("perms[b'q']", '1')), None)

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:92-94`:

```python
    if isinstance(value, Mapping):
        children = [(f"{name}[{key}]", item) for key, item in value.items()]
    elif is_collection(value):
```

### Context

- **Callers:** `flatten_pairs` is used at `endpoint/src/endpoint/codecs/form_codec.py:49`, `endpoint/src/endpoint/messages/query.py:68`, `endpoint/src/endpoint/messages/query.py:103`. Found by searching for the name.
- **Related findings:** engine.requests-02, engine.requests-01, messages.query-01.

### Fix

**The verifier's correction. It wins over the first proposal below:**

I-005 is only partly closed: keys here, parameter names (engine.requests-02) and `options.params` values (engine.requests-01) each build their text without `query_scalar`. They are separate code sites, so three changes.

**First proposal:**

children = [
          (f"{name}[{render_named(name, key, query_scalar)}]", item)
          for key, item in value.items()
      ]

  Uses `query_scalar`, not `render`: a marker's encoder is for values. Tried alone in a copy: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

Differences seen: an enum key is written as its value, a `bool` key in lower case, and a `None` or `bytes` key now raises `RequestValidationError`. By the same rule, a `datetime` key is written with a `T`, and a tuple key raises. `str`, `int`, `date` and `StrEnum` keys stay the same. A mapping of 50 entries takes about 98 us, up from about 80 us. Lists and scalars do not change.

### Test

In `tests/test_encoding.py`; fails now, passes with the fix:

      class Bound(str, Enum):
          LEAST = "gte"


      def test_a_mapping_key_is_written_as_a_value_is():
          api = serve(Items)
          api.c.get(0, {Bound.LEAST: 5, True: 1})
          assert api.transport.last.query == (("ids[gte]", "5"), ("ids[true]", "1"))
          with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
              api.c.get(0, {b"x": 1})

### Verified

confirmed -- output rerun; the fix alone passes the suite and the test catches it

## messages.query-03: Encoders in mappings, other mapping types and several refusals are not tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/query.py:67-68`, `endpoint/src/endpoint/messages/query.py:92`, `endpoint/src/endpoint/messages/query.py:99`, `endpoint/src/endpoint/messages/query.py:103`, `endpoint/src/endpoint/messages/query.py:113`, `endpoint/src/endpoint/messages/query.py:141`, `endpoint/src/endpoint/messages/query.py:183`. `encode_query` lines 67-68; `flatten_pairs` lines 92, 99, 103; `encode_collection` line 113; `is_collection` line 141; `query_scalar` line 183
- Files: `endpoint/tests/test_core.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Ten mutations that change what is sent or raised pass the whole suite. The worst: a marker's `encoder` can be ignored inside a mapping, `COMMA` with an empty list can send `id=`, and a `bytearray` can be sent as a list of numbers.

### Evidence

Mutations 2, 4, 5, 13, 14, 15, 16, 20, 21 and 29 below. Each gave `1603 passed, 1 skipped`, the same as the unmutated copy.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 68 | a mapping ignores `render` | `tests` | survived | messages.query-03 |
| 4 | 67 | `dict` instead of `Mapping` in `encode_query` | `tests` | survived | messages.query-03 |
| 5 | 92 | `dict` instead of `Mapping` in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 13 | 99 | `render` ignored in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 14 | 99 | error not named in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 15 | 103 | `render` not passed to nested values | `tests` | survived | messages.query-03 |
| 16 | 113 | empty check removed | `tests` | survived | messages.query-03 |
| 20 | 141 | `bytearray` is a collection | `tests` | survived | messages.query-03 |
| 21 | 141 | `memoryview` is a collection | `tests` | survived | messages.query-03 |
| 29 | 183 | `__iter__` check removed | `tests` | survived | messages.query-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/query.py:66-69`:

```python
    text = render or query_scalar
    if isinstance(value, Mapping):
        return flatten_pairs(name, value, text)

```

`endpoint/src/endpoint/messages/query.py:91-93`:

```python
    """
    if isinstance(value, Mapping):
        children = [(f"{name}[{key}]", item) for key, item in value.items()]
```

`endpoint/src/endpoint/messages/query.py:98-104`:

```python
    else:
        return [(name, render_named(name, value, render or query_scalar))]

    return [
        pair for key, item in children
        for pair in flatten_pairs(key, item, render)
    ]
```

`endpoint/src/endpoint/messages/query.py:112-114`:

```python
    """Return one collection's query pairs under `style`."""
    if not items:
        return []
```

`endpoint/src/endpoint/messages/query.py:140-142`:

```python
    return isinstance(value, (Collection, Iterator)) and not isinstance(
        value, (str, bytes, bytearray, memoryview, Mapping),
    )
```

`endpoint/src/endpoint/messages/query.py:182-184`:

```python
    if (isinstance(value, (bytes, bytearray, memoryview))
            or hasattr(kind, "__iter__") or kind.__str__ is object.__str__):
        raise RequestValidationError(
```

### Context

- **Callers:** `encode_query` is used at `endpoint/src/endpoint/engine/requests.py:174`, `endpoint/src/endpoint/operations/arguments.py:160`, `endpoint/src/endpoint/operations/arguments.py:170`; `flatten_pairs` is used at `endpoint/src/endpoint/codecs/form_codec.py:49`, `endpoint/src/endpoint/messages/query.py:68`, `endpoint/src/endpoint/messages/query.py:103`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

Add the tests under Test. No source change.

**Trade-offs and behavior changes:**

None for users: only tests change. With them the `tests` folder passes on the unchanged source on 3.12 (1612 passed) and 3.14 (1614 passed).

### Test

Each of the ten mutations fails at least one of these. The empty-list test replaces the one of the same name in `tests/test_core.py`; the rest go in `tests/test_encoding.py`:

      class Encoded(Namespace[dict]):
          @operation.get("/x")
          def get(
              self, at: Annotated[Any, Query(encoder=lambda v: f"{v:.2f}")],
          ) -> dict: ...


      def test_an_encoder_applies_at_every_depth_of_a_mapping():
          api = serve(Encoded)
          api.c.get({"gte": 1, "in": [2]})
          assert api.transport.last.query == (("at[gte]", "1.00"), ("at[in][0]", "2.00"))


      def test_any_mapping_is_written_in_brackets():
          api = serve(Items)
          api.c.get(0, MappingProxyType({"a": MappingProxyType({"b": 1})}))
          assert api.transport.last.query == (("ids[a][b]", "1"),)


      @pytest.mark.parametrize("style", QueryStyle)
      def test_an_empty_collection_emits_nothing(style):
          assert encode_query("id", [], style) == []


      @pytest.mark.parametrize("value", [bytearray(b"x"), memoryview(b"x")])
      def test_a_buffer_is_refused_in_a_query(value):
          with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
              serve(Items).c.get(1, value)


      def test_a_refused_form_value_is_named():
          with pytest.raises(RequestEncodingError, match=r"'a\[b\]' cannot be sent"):
              FormCodec().encode({"a": {"b": b"x"}})


      class Several:
          def __iter__(self):
              return iter([1])

          def __str__(self) -> str:
              return "several"


      def test_an_iterable_with_its_own_text_is_refused():
          api = serve(Items)
          with pytest.raises(RequestValidationError, match="no text form"):
              api.c.get(Several())

### Verified

confirmed -- mutations 2, 4, 5, 13, 14, 15, 16, 20, 21 and 29 rerun: each passes the full `tests` folder and fails with the proposed tests

## messages.query-04: Nothing says that `style` is ignored inside a mapping

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/query.py:47-48`. `encode_query` docstring, lines 47-48; also the `style` text in `params/query.py` and "Query styles" in `docs/operations.md`
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/src/endpoint/params/query.py`, `endpoint/docs/operations.md`, `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A list inside a mapping is always written as `name[key][0]`, whatever `style` was asked for. The docstring says only that a scalar ignores the style. An SDK author who writes `Query(style=QueryStyle.COMMA)` for a JSON:API filter gets indexed names, with no error.

### Evidence

An operation on `Items` with `filter: Annotated[Any, Query(style=QueryStyle.COMMA)]`:

      [1, 2]            -> (('filter', '1,2'),)
      {"post": [1, 2]}  -> (('filter[post][0]', '1'), ('filter[post][1]', '2'))

  JSON:API recommends `GET /comments?filter[post]=1,2` (https://jsonapi.org/recommendations/, Filtering). The behaviour itself has a reason: `flatten_pairs` is shared with form bodies, whose convention is `parent[0]`. So the text needs to change, not the code.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:46-49`:

```python

    A collection renders per `style`; a scalar renders as one pair
    regardless of it. A mapping renders as ``name[key]`` pairs.

```

### Context

- **Callers:** `encode_query` is used at `endpoint/src/endpoint/engine/requests.py:174`, `endpoint/src/endpoint/operations/arguments.py:160`, `endpoint/src/endpoint/operations/arguments.py:170`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

`encode_query`:

      A collection renders per `style`; a scalar renders as one pair
      regardless of it. A mapping renders as ``name[key]`` pairs, and a
      collection inside one as ``name[key][0]`` whatever `style` is.

  `params/query.py`:

      style : `QueryStyle`
          How a list, tuple or set value is serialised. One inside a
          mapping is always indexed, as in ``name[key][0]``.

  `docs/operations.md`:

      A mapping renders as `name[key]=value`, and
      a collection inside it as `name[key][0]=value` whatever the style.

  Tried alone in a copy: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

Text only; no behaviour changes. Following `style` inside a mapping would serve JSON:API, but would change what the default `REPEAT` sends today, so it would be a separate design decision. An SDK can join the list itself: `{"post": "1,2"}`.

### Test

`test_a_set_inside_a_mapping_is_indexed` already fixes the default style. No test can check the text.

The hunt named no test file. `endpoint/tests/test_core.py` is where tests of this code are now.

### Verified

confirmed -- output rerun, and jsonapi.org/recommendations shows `filter[post]=1,2`

## messages.query-05: The bytes check in `query_scalar` can never decide anything

- Severity: low
- Type: simplicity
- Where: `endpoint/src/endpoint/messages/query.py:182-183`. `query_scalar`, lines 182-183
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: rejected
- Question: none
- Note: Not worth changing: not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees

### Problem

`bytes`, `bytearray` and `memoryview` all define `__iter__`, so the `hasattr(kind, "__iter__")` test on the next line already refuses them. A reader has to work out why both are there.

### Evidence

Mutation 28 replaces the check with `False` and the suite passes. On 3.12 and 3.14, `[hasattr(t, "__iter__") for t in (bytes, bytearray, memoryview)]` prints `[True, True, True]`. A subclass inherits it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 28 | 182 | bytes check removed | `tests` | survived | messages.query-05: it changes nothing |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:181-184`:

```python
    kind = type(value)
    if (isinstance(value, (bytes, bytearray, memoryview))
            or hasattr(kind, "__iter__") or kind.__str__ is object.__str__):
        raise RequestValidationError(
```

### Context

- **Callers:** `query_scalar` is used at `endpoint/src/endpoint/engine/parts.py:47`, `endpoint/src/endpoint/messages/query.py:66`, `endpoint/src/endpoint/messages/query.py:99`, `endpoint/src/endpoint/messages/segments.py:48`, `endpoint/src/endpoint/params/base.py:54`. Found by searching for the name.
- **Related findings:** messages.query-03.

### Fix

kind = type(value)
      if hasattr(kind, "__iter__") or kind.__str__ is object.__str__:

  Tried alone in a copy, with the tests of messages.query-03: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

None found. About 55 values, the three byte types among them, gave the same results and messages before and after, and the timings are the same. The docstring still names bytes, which is still true.

### Test

The existing `b"x"` cases and `test_a_buffer_is_refused_in_a_query` from messages.query-03.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

rejected -- not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees

## Considered

- `COMMA` and `SPACE` do not escape an item that holds the separator: `["a,b", "c"]` is sent as `a,b,c`. These conventions define no escape, and an `encoder` can add one.
- `None` in a list raises, but `None` in a mapping is sent as empty text. Both are documented, and form APIs use empty text to clear a field.
- A dataclass or other model passed as a query value is refused, not spread. `spread=True` is the way to ask for that.
- The error says "set encoder= on its marker" even where there is no marker, as with `params=` or a form body. The first half, "pass text", always applies, and the function cannot know who called it.
- `query_scalar` also writes headers, path values and multipart fields, so its name is narrower than its use. `encode_segment` says on purpose that a value reads the same in a path as in a query.
- `NaN`, infinity and `1e+22` are sent as Python writes them. No common wire form exists, and an `encoder` covers an API that needs one.
- Text that UTF-8 cannot write passes through here. `HTTPXTransport` then raises `RequestValidationError`, and a form body raises `RequestEncodingError`.
- The final `raise AssertionError` in `encode_collection` cannot be reached with a `QueryStyle`, and the comment there says so. Because `QueryStyle` is a `StrEnum`, the plain text `"comma"` works too.
- No entry in `elsewhere.md` names this module.

Every mutation tried is in `../original/modules/messages.query.md`.

## Minor

- none

## Unproven

- none
