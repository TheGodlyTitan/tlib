---
id: OTHER-0001
title: "A pause on a busy machine makes the generated-input tests fail at random"
type: other
severity: low
status: fixed
where: "tests/test_properties.py:181-190"
symbol: "test_no_header_text_breaks_reading_a_response"
files:
  - "tests/test_properties.py"
depends: []
after: []
known_as:
  - "HUNT-002/messages.response-02"
question: ""
answer: ""
note: ""
commits:
  - "8e9ff3d3b4b188090e16444026943a1dfe3b7f9e"
duplicate_of: ""
---

## Problem

Hypothesis fails a test if one example takes over 200 ms, unless told not to. These examples take well under a millisecond, but a machine running several suites can pause for longer. The test then fails although the code is right.

- **Actual:** A failure that does not come back, as seen once in the review before hunt 001.
- **Expected:** A test fails only when the code is wrong.
- **Who meets it:** Whoever runs the suite on a loaded machine, as every hunt does.

## Evidence

```python
# Run in endpoint/ with src on the path. One example is held up for 300 ms.
import sys, time, pytest

class Pause:
    @pytest.fixture(autouse=True)
    def pause(self, monkeypatch):
        from endpoint.messages import response
        real, calls = response.read_charset, []
        def slow(label):
            calls.append(1)
            if len(calls) == 40: time.sleep(0.3)
            return real(label)
        monkeypatch.setattr(response, "read_charset", slow)
        yield

sys.exit(pytest.main(["-q", "tests/test_properties.py", "-k", "no_header_text"], plugins=[Pause()]))
```

```text
Unreliable test timings! On an initial run, this test took 300.36ms, which exceeded the deadline of 200.00ms, but on a subsequent run it took 0.06 ms, which did not.
hypothesis.errors.DeadlineExceeded: Test took 300.36ms, which exceeds the deadline of 200.00ms.
1 failed, 27 deselected in 3.25s
```

Python 3.14.3, hypothesis 6.178.0. That a pause caused the one real failure is likely but not proven, since its output was not kept. What was ruled out: the test alone passed 12 of 12 times on each of 3.12 and 3.14, and 1.46 million header texts made from pieces of dates, links and charsets broke nothing, the slowest taking 8 ms.

## Cause

`settings(deadline=None)` is on two of the tests in the file. The others use Hypothesis's default of 200 ms. Hypothesis turns the limit off by itself only where it sees a CI service.

## Context

- **Known as the doubt on `test_no_header_text_breaks_reading_a_response`.**
- **Callers:** none; only tests change.
- **Same fault elsewhere:** every test in `test_properties.py` without `deadline=None`. No other test file uses Hypothesis.
- **Must keep working:** `max_examples=300` on the two tests that set it.
- **Useful:** none.

Legacy HUNT-002/messages.response-02 · local/endpoint/hunts/002/findings.md:126 · local/endpoint/hunts/002/modules/messages.response.md:91

`endpoint/tests/test_properties.py:181-190`, `test_no_header_text_breaks_reading_a_response`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 8e9ff3d.

## Fix

Turn the limit off once for the file, and drop the two `deadline=None` arguments it replaces.

```python
settings.register_profile("steady", deadline=None)
settings.load_profile("steady")
```

- **Tried:** Yes, with the two arguments removed: the paused run passes on 3.12 and 3.14, the full suite passes on both, and ruff, mypy and pyright are clean. With `CI=1` the profile keeps Hypothesis's own CI settings.
- **Behavior changes:** none
- **Trade-offs:** A test in this file no longer notices code that becomes slow. It hardly did: the texts are short, and the quadratic `Link` pattern passed it. messages.response-01 is the test for that.
- **Rejected:** `@settings(deadline=None)` on each test: easy to forget on the next one.

## Test

No test can show this. Run the script above, and it passes.

## Verified

Reproduced on 3.12 and 3.14. No slow path is hidden: 6,000 header texts of up to 400 pieces took 31 ms at most, and 23 repeated shapes of 60,000 characters in each of three headers stayed under 0.1 s, on both.
