# messages.query
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 0 revised, 1 rejected

## messages.query-01: An enum flag is sent as its separate bits, dropped, or fails
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; `git show 52c65d3^` confirms the regression from the I-005 fix; the fix alone passes the suite and the test catches it
- Final severity: low
- Correction: The test's imports go at the top of `tests/test_encoding.py`.
- Where:     `is_collection`, lines 135-142
- Type:      bug
- Severity:  low
- Problem:   A `Flag` or `IntFlag` member has `__iter__`, `__len__` and `__contains__`, so `is_collection` takes it for a collection. `docs/operations.md` promises "enum members as their value", and `query_scalar` says the same. In a query, `READ|WRITE` (3) goes out as `perms=1&perms=2`, and an empty flag (0) is left out, both with no error. In a multipart body a flag is refused as "a list inside a list". In `FormCodec.encode` called directly it ends in `RecursionError`. A path and a header send `3` correctly. Low only because no example client sends a flag; for one that does, the data sent is wrong. This is a regression from the fix for I-005: before it, only list, tuple, set and frozenset were collections.
- Evidence:  Script, same output on 3.12 and 3.14:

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
- Fix:       Exclude `Flag`, which `IntFlag` inherits:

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
- Trade-off: A caller who passes a flag to mean "each bit as its own parameter" must now pass `list(flag)`. About 55 other values (scalars, enums, collections, mappings) gave the same output before and after. Not `Enum` instead of `Flag`: that would also change a `class E(tuple, Enum)` member, which is sent item by item today. Speed: no difference beyond noise (about 1.3 us for an int, 26 us for a list of 50).
- Test:      In `tests/test_encoding.py`; fails now, passes with the fix:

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

## messages.query-02: A mapping's keys are written as Python text
- Verdict:   confirmed -- output rerun; the fix alone passes the suite and the test catches it
- Final severity: low
- Correction: I-005 is only partly closed: keys here, parameter names (engine.requests-02) and `options.params` values (engine.requests-01) each build their text without `query_scalar`. They are separate code sites, so three changes.
- Where:     `flatten_pairs`, line 93
- Type:      bug
- Severity:  low
- Problem:   A mapping's values go through `query_scalar`, but its keys go through an f-string. An enum member is sent as `gte` when it is a value and as `Op.GTE` when it is a key. `True` becomes `True`, not `true`, and a `bytes` key is sent as `b'q'`. The API gets a parameter it does not know, and the caller sees no error. I-005 stopped values being sent as Python text; this is the part it missed. A `StrEnum` or plain text key is right today. A form body sent through a client is not affected, because its keys pass through JSON first. No example passes a mapping as a query value.
- Evidence:  With `Items`, `api` and `show` from messages.query-01, and `class Op(str, Enum): GTE="gte"`; same on 3.12 and 3.14:

        show("enum as value",lambda:api.items.get(Op.GTE))
        show("mapping, enum key",lambda:api.items.get({Op.GTE:5}))
        show("mapping, bool key",lambda:api.items.get({True:5}))
        show("mapping, None/bytes key",lambda:api.items.get({None:5,b"q":1}))

        enum as value -> ('/x', (('perms', 'gte'),), None)
        mapping, enum key -> ('/x', (('perms[Op.GTE]', '5'),), None)
        mapping, bool key -> ('/x', (('perms[True]', '5'),), None)
        mapping, None/bytes key -> ('/x', (('perms[None]', '5'), ("perms[b'q']", '1')), None)
- Fix:

        children = [
            (f"{name}[{render_named(name, key, query_scalar)}]", item)
            for key, item in value.items()
        ]

    Uses `query_scalar`, not `render`: a marker's encoder is for values. Tried alone in a copy: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.
- Trade-off: Differences seen: an enum key is written as its value, a `bool` key in lower case, and a `None` or `bytes` key now raises `RequestValidationError`. By the same rule, a `datetime` key is written with a `T`, and a tuple key raises. `str`, `int`, `date` and `StrEnum` keys stay the same. A mapping of 50 entries takes about 98 us, up from about 80 us. Lists and scalars do not change.
- Test:      In `tests/test_encoding.py`; fails now, passes with the fix:

        class Bound(str, Enum):
            LEAST = "gte"


        def test_a_mapping_key_is_written_as_a_value_is():
            api = serve(Items)
            api.c.get(0, {Bound.LEAST: 5, True: 1})
            assert api.transport.last.query == (("ids[gte]", "5"), ("ids[true]", "1"))
            with pytest.raises(RequestValidationError, match="'ids' cannot be sent"):
                api.c.get(0, {b"x": 1})

## messages.query-03: Encoders in mappings, other mapping types and several refusals are not tested
- Verdict:   confirmed -- mutations 2, 4, 5, 13, 14, 15, 16, 20, 21 and 29 rerun: each passes the full `tests` folder and fails with the proposed tests
- Final severity: low
- Where:     `encode_query` lines 67-68; `flatten_pairs` lines 92, 99, 103; `encode_collection` line 113; `is_collection` line 141; `query_scalar` line 183
- Type:      test
- Severity:  low
- Problem:   Ten mutations that change what is sent or raised pass the whole suite. The worst: a marker's `encoder` can be ignored inside a mapping, `COMMA` with an empty list can send `id=`, and a `bytearray` can be sent as a list of numbers.
- Evidence:  Mutations 2, 4, 5, 13, 14, 15, 16, 20, 21 and 29 below. Each gave `1603 passed, 1 skipped`, the same as the unmutated copy.
- Fix:       Add the tests under Test. No source change.
- Trade-off: None for users: only tests change. With them the `tests` folder passes on the unchanged source on 3.12 (1612 passed) and 3.14 (1614 passed).
- Test:      Each of the ten mutations fails at least one of these. The empty-list test replaces the one of the same name in `tests/test_core.py`; the rest go in `tests/test_encoding.py`:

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

## messages.query-04: Nothing says that `style` is ignored inside a mapping
- Verdict:   confirmed -- output rerun, and jsonapi.org/recommendations shows `filter[post]=1,2`
- Final severity: low
- Where:     `encode_query` docstring, lines 47-48; also the `style` text in `params/query.py` and "Query styles" in `docs/operations.md`
- Type:      contract
- Severity:  low
- Problem:   A list inside a mapping is always written as `name[key][0]`, whatever `style` was asked for. The docstring says only that a scalar ignores the style. An SDK author who writes `Query(style=QueryStyle.COMMA)` for a JSON:API filter gets indexed names, with no error.
- Evidence:  An operation on `Items` with `filter: Annotated[Any, Query(style=QueryStyle.COMMA)]`:

        [1, 2]            -> (('filter', '1,2'),)
        {"post": [1, 2]}  -> (('filter[post][0]', '1'), ('filter[post][1]', '2'))

    JSON:API recommends `GET /comments?filter[post]=1,2` (https://jsonapi.org/recommendations/, Filtering). The behaviour itself has a reason: `flatten_pairs` is shared with form bodies, whose convention is `parent[0]`. So the text needs to change, not the code.
- Fix:       `encode_query`:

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
- Trade-off: Text only; no behaviour changes. Following `style` inside a mapping would serve JSON:API, but would change what the default `REPEAT` sends today, so it would be a separate design decision. An SDK can join the list itself: `{"post": "1,2"}`.
- Test:      `test_a_set_inside_a_mapping_is_indexed` already fixes the default style. No test can check the text.

## messages.query-05: The bytes check in `query_scalar` can never decide anything
- Verdict:   rejected -- not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees
- Where:     `query_scalar`, lines 182-183
- Type:      simplicity
- Severity:  low
- Problem:   `bytes`, `bytearray` and `memoryview` all define `__iter__`, so the `hasattr(kind, "__iter__")` test on the next line already refuses them. A reader has to work out why both are there.
- Evidence:  Mutation 28 replaces the check with `False` and the suite passes. On 3.12 and 3.14, `[hasattr(t, "__iter__") for t in (bytes, bytearray, memoryview)]` prints `[True, True, True]`. A subclass inherits it.
- Fix:

        kind = type(value)
        if hasattr(kind, "__iter__") or kind.__str__ is object.__str__:

    Tried alone in a copy, with the tests of messages.query-03: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.
- Trade-off: None found. About 55 values, the three byte types among them, gave the same results and messages before and after, and the timings are the same. The docstring still names bytes, which is still true.
- Test:      The existing `b"x"` cases and `test_a_buffer_is_refused_in_a_query` from messages.query-03.

## Elsewhere
### messages.query-E1: An enum member used as a parameter name is sent as `Op.GTE`
- Verdict:   confirmed -- covered by engine.requests-02
- Final severity: low
- Owner: engine.requests-02
- Module:    engine.requests
- Severity:  low
- Problem:   `direct_call` and `build_call` pass the names in `params=` and `RequestOptions(params=...)` through as they are. The type is `Mapping[str, ...]`, and a `class Op(str, Enum)` member is a `str`, so a type checker accepts it. `urlencode` then writes `str(name)`, which is `Op.GTE`. A `StrEnum` is right. This is the top-level form of messages.query-02, but that fix does not reach it. No example does this.
- Evidence:  Same on 3.12 and 3.14:

        from enum import Enum
        from endpoint import *
        from endpoint.testing import MockTransport, Route
        from endpoint.transports.httpx_messages import complete_url
        class Op(str, Enum): GTE="gte"
        class Api(Client): HOST="https://api.test"
        t=MockTransport([Route.json("GET","/x",{})]); api=Api(transport=t)
        api.request("GET","/x",dict,params={Op.GTE:5}); c=t.last
        print(c.query, complete_url(Request("GET","https://api.test/x",tuple(c.query))))
        api.request("GET","/x",dict,options=RequestOptions(params={Op.GTE:"5"}))
        print(t.last.query)

        ((<Op.GTE: 'gte'>, '5'),) https://api.test/x?Op.GTE=5
        ((<Op.GTE: 'gte'>, '5'),)

## Mutations
Run on 3.14, each in its own copy, against the full `tests` folder.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | unmutated copy | `tests` | 1603 passed, 1 skipped | baseline |
| 1 | 66 | `render` ignored | `tests` | caught (1 failed) | |
| 2 | 68 | a mapping ignores `render` | `tests` | survived | messages.query-03 |
| 3 | 67 | mapping branch removed | `tests` | caught (2 failed) | |
| 4 | 67 | `dict` instead of `Mapping` in `encode_query` | `tests` | survived | messages.query-03 |
| 5 | 92 | `dict` instead of `Mapping` in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 6 | 74 | a scalar's error does not name the argument | `tests` | caught (2 failed) | |
| 7 | 71 | an item's error does not name the argument | `tests` | caught (3 failed) | |
| 8 | 93 | key joined with a dot, not brackets | `tests` | caught (7 failed) | |
| 9 | 95 | `[]` instead of the index | `tests` | caught (4 failed) | |
| 10 | 95 | index starts at 1 | `tests` | caught (4 failed) | |
| 11 | 97 | nested `None` sent as `None` | `tests` | caught (2 failed) | |
| 12 | 97 | nested `None` left out | `tests` | caught (2 failed) | |
| 13 | 99 | `render` ignored in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 14 | 99 | error not named in `flatten_pairs` | `tests` | survived | messages.query-03 |
| 15 | 103 | `render` not passed to nested values | `tests` | survived | messages.query-03 |
| 16 | 113 | empty check removed | `tests` | survived | messages.query-03 |
| 17 | 140 | `Iterator` removed | `tests` | caught (1 failed) | |
| 18 | 140 | only list, tuple, set and frozenset | `tests` | caught (3 failed) | |
| 19 | 141 | `bytes` is a collection | `tests` | caught (2 failed) | |
| 20 | 141 | `bytearray` is a collection | `tests` | survived | messages.query-03 |
| 21 | 141 | `memoryview` is a collection | `tests` | survived | messages.query-03 |
| 22 | 141 | a mapping is a collection | `tests` | caught (1 failed) | |
| 23 | 171 | an enum's value is not taken | `tests` | caught (1 failed) | |
| 24 | 173 | `True` not lower case | `tests` | caught (7 failed) | |
| 25 | 175 | `False` not lower case | `tests` | caught (1 failed) | |
| 26 | 176 | date and time branch removed | `tests` | caught (1 failed) | |
| 27 | 178 | `int` and `float` not named | `tests`, then `tests/test_core.py` | caught | The full run failed many tests but did not finish in time. `test_core.py` alone, stopping at the first failure: 1 failed |
| 28 | 182 | bytes check removed | `tests` | survived | messages.query-05: it changes nothing |
| 29 | 183 | `__iter__` check removed | `tests` | survived | messages.query-03 |
| 30 | 183 | `__str__` check removed | `tests` | caught (4 failed) | |

## Considered and kept
- `COMMA` and `SPACE` do not escape an item that holds the separator: `["a,b", "c"]` is sent as `a,b,c`. These conventions define no escape, and an `encoder` can add one.
- `None` in a list raises, but `None` in a mapping is sent as empty text. Both are documented, and form APIs use empty text to clear a field.
- A dataclass or other model passed as a query value is refused, not spread. `spread=True` is the way to ask for that.
- The error says "set encoder= on its marker" even where there is no marker, as with `params=` or a form body. The first half, "pass text", always applies, and the function cannot know who called it.
- `query_scalar` also writes headers, path values and multipart fields, so its name is narrower than its use. `encode_segment` says on purpose that a value reads the same in a path as in a query.
- `NaN`, infinity and `1e+22` are sent as Python writes them. No common wire form exists, and an `encoder` covers an API that needs one.
- Text that UTF-8 cannot write passes through here. `HTTPXTransport` then raises `RequestValidationError`, and a form body raises `RequestEncodingError`.
- The final `raise AssertionError` in `encode_collection` cannot be reached with a `QueryStyle`, and the comment there says so. Because `QueryStyle` is a `StrEnum`, the plain text `"comma"` works too.
- No entry in `elsewhere.md` names this module.

## Unproven
None.
