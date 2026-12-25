---
id: CONTRACT-0037
title: "Nothing says that `style` is ignored inside a mapping"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/query.py:47-48"
symbol: "encode_query"
files:
  - "src/endpoint/messages/query.py"
  - "src/endpoint/params/query.py"
  - "docs/operations.md"
  - "tests/test_core.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.query-04"
question: ""
answer: ""
note: ""
commits:
  - "6728d8c2e18bf92b6a5ec27fb33a58766b4546c2"
duplicate_of: ""
---

## Problem

A list inside a mapping is always written as `name[key][0]`, whatever `style` was asked for. The docstring says only that a scalar ignores the style. An SDK author who writes `Query(style=QueryStyle.COMMA)` for a JSON:API filter gets indexed names, with no error.

## Evidence

An operation on `Items` with `filter: Annotated[Any, Query(style=QueryStyle.COMMA)]`:

      [1, 2]            -> (('filter', '1,2'),)
      {"post": [1, 2]}  -> (('filter[post][0]', '1'), ('filter[post][1]', '2'))

  JSON:API recommends `GET /comments?filter[post]=1,2` (https://jsonapi.org/recommendations/, Filtering). The behaviour itself has a reason: `flatten_pairs` is shared with form bodies, whose convention is `parent[0]`. So the text needs to change, not the code.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:46-49`:

```python

    A collection renders per `style`; a scalar renders as one pair
    regardless of it. A mapping renders as ``name[key]`` pairs.

```

## Context

- **Callers:** `encode_query` is used at `endpoint/src/endpoint/engine/requests.py:174`, `endpoint/src/endpoint/operations/arguments.py:160`, `endpoint/src/endpoint/operations/arguments.py:170`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

Legacy HUNT-001/messages.query-04 · local/endpoint/hunts/001/findings.md:278 · local/endpoint/hunts/001/modules/messages.query.md:386

`endpoint/src/endpoint/messages/query.py:47-48`. `encode_query` docstring, lines 47-48; also the `style` text in `params/query.py` and "Query styles" in `docs/operations.md`

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.query.md:187, trace.md:191. Raised low, verdict confirmed, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits 6728d8c.

## Fix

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

## Test

`test_a_set_inside_a_mapping_is_indexed` already fixes the default style. No test can check the text.

The hunt named no test file. `endpoint/tests/test_core.py` is where tests of this code are now.

## Verified

confirmed -- output rerun, and jsonapi.org/recommendations shows `filter[post]=1,2`
