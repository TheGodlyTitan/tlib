---
id: CONTRACT-0002
title: "The class docstring says Rails reads `parent[0]` as a list, and it does not"
type: contract
severity: medium
status: fixed
where: "src/endpoint/codecs/form_codec.py:31-32"
symbol: "FormCodec"
files:
  - "src/endpoint/codecs/form_codec.py"
  - "tests/test_formats.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.form_codec-01"
question: ""
answer: ""
note: ""
commits:
  - "17a51a5212b5d5250e7de7ab5ef7dda780c1612c"
duplicate_of: ""
---

## Problem

The docstring says a list becomes `parent[0]`, "which is the convention Stripe, PHP and Rails share". Rails (through Rack) reads `tags[0]=a` as a mapping `{"0" => "a"}`, not as a list. A client for a Rails API that trusts the sentence sends every list in the wrong shape. This is a public class. `FormCodec` cannot send the Rails form `tags[]=a&tags[]=b` either, because dictionary keys are unique, so such a client needs its own codec or a `bytes` body.

## Evidence

Rails Guides, "Hash and Array Parameters": "To send an array of values, append an empty pair of square brackets `[]` to the key name" (https://guides.rubyonrails.org/action_controller_overview.html). Rack 3.1.8, `lib/rack/query_parser.rb`, `_normalize_params` (https://github.com/rack/rack/blob/v3.1.8/lib/rack/query_parser.rb). For `tags[0]`, `k = "tags"` and `after = "[0]"` (lines 106-109). `[0]` is not `[]`, so the last branch runs (lines 157-160): `params[k] ||= make_params`, a hash, with key `"0"`. Ruby is not installed here, so this is read from the source and not run.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:30-33`:

```python

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which is the convention Stripe, PHP and Rails share.
    """
```

## Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

Legacy HUNT-001/codecs.form_codec-01 · local/endpoint/hunts/001/findings.md:94 · local/endpoint/hunts/001/modules/codecs.form_codec.md:6

`endpoint/src/endpoint/codecs/form_codec.py:31-32`. `FormCodec` docstring, lines 31-32

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.form_codec.md:5, trace.md:117. Raised medium, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 17a51a5.

## Fix

Correct the sentence:

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which Stripe and PHP read as a list. Rails reads
    ``parent[0]`` as a mapping keyed ``"0"``, not as a list.

**Trade-offs and behavior changes:**

None. Only the docstring changes. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff (`src`, `tests`) and mypy clean.

## Test

A docstring cannot be tested. The wire form is already pinned by `test_a_body_is_written_in_its_declared_format`.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

## Verified

confirmed -- Rack 3.1.8 treats only `[]` as an array, any other bracket as a hash key; the Rails claim in the docstring of a public class is wrong
