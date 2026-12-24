# Module: messages.response

- Stage: verified
- File: endpoint/src/endpoint/messages/response.py

## messages.response-01: If the protection against a hostile `Link` header is lost, the tests still pass, only a minute slower

- Severity: low
- Type: test
- Where: `endpoint/tests/test_messages.py:261-262`, `test_a_link_header_of_unclosed_urls_is_read_at_once`
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Hunt 001 fixed a `Link` header that could hold a client up for seconds. The test for that fix checks only the result, which was always right. It does not check the time.

- **Actual:** With the fix undone the whole suite passes.
- **Expected:** The test's name says "is read at once", so it should fail.
- **Who meets it:** Whoever next edits `LINK_PATTERN`.

### Evidence

```python
# In endpoint/src/endpoint/messages/response.py, the pattern before the fix:
LINK_PATTERN = re.compile(
    r'<([^>]*)>((?:=\s*"(?:[^"\\]|\\.)*"|[^<])*)',
)

# Then: python -m pytest -q -n 3
# and:  python -m pytest -q --durations=2 tests/test_messages.py
# and this:
import time
from endpoint import Response
for size in (30_000, 100_000):
    start = time.perf_counter()
    Response(200, {"Link": "<" * size}).links
    print(size, round(time.perf_counter() - start, 3))
```

```text
3031 passed, 1 skipped, 8 xfailed in 80.00s
60.26s call     tests/test_messages.py::test_a_link_header_of_unclosed_urls_is_read_at_once
30000 3.387
100000 48.813
```

Python 3.14.3. With the real pattern both sizes print 0.0.

### Cause

The test asserts `links == {}`, which holds for both patterns.

### Context

- **Known as the doubt on messages.response-02 of hunt 001.**
- **Callers:** none; only the test changes.
- **Same fault elsewhere:** not looked for.
- **Must keep working:** the assertion that `links` is empty.
- **Useful:** no test measures time yet, and `pytest-timeout` is not a dependency.

### Fix

Measure the time, and use fewer characters so that a failure takes seconds and not a minute. `process_time` counts only this process's own work, so a busy machine cannot fail the test. Import it from `time`.

```python
def test_a_link_header_of_unclosed_urls_is_read_at_once():
    start = process_time()
    assert Response(200, {"Link": "<" * 30_000}).links == {}
    # Under a millisecond, and over three seconds if the time is quadratic.
    assert process_time() - start < 1
```

- **Tried:** Yes: passes on 3.12 and 3.14. With the old pattern it fails after 5 to 6 s on both, at 5.3 s and 6.0 s of work.
- **Behavior changes:** none
- **Trade-offs:** A machine more than three times faster would need more characters.
- **Rejected:** Adding `pytest-timeout`: a dependency for one test.

### Test

This is the test.

### Verified

Put the old pattern back in a scratch copy: the whole suite still passes on 3.14 (3031 passed), and the new test fails on 3.12 and 3.14 in about 6 s. Changed `perf_counter` to `process_time`, so that a pause cannot fail it.

## messages.response-02: A pause on a busy machine makes the generated-input tests fail at random

- Severity: low
- Type: other
- Where: `endpoint/tests/test_properties.py:181-190`, `test_no_header_text_breaks_reading_a_response`
- Files: `endpoint/tests/test_properties.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Hypothesis fails a test if one example takes over 200 ms, unless told not to. These examples take well under a millisecond, but a machine running several suites can pause for longer. The test then fails although the code is right.

- **Actual:** A failure that does not come back, as seen once in the review before hunt 001.
- **Expected:** A test fails only when the code is wrong.
- **Who meets it:** Whoever runs the suite on a loaded machine, as every hunt does.

### Evidence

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

### Cause

`settings(deadline=None)` is on two of the tests in the file. The others use Hypothesis's default of 200 ms. Hypothesis turns the limit off by itself only where it sees a CI service.

### Context

- **Known as the doubt on `test_no_header_text_breaks_reading_a_response`.**
- **Callers:** none; only tests change.
- **Same fault elsewhere:** every test in `test_properties.py` without `deadline=None`. No other test file uses Hypothesis.
- **Must keep working:** `max_examples=300` on the two tests that set it.
- **Useful:** none.

### Fix

Turn the limit off once for the file, and drop the two `deadline=None` arguments it replaces.

```python
settings.register_profile("steady", deadline=None)
settings.load_profile("steady")
```

- **Tried:** Yes, with the two arguments removed: the paused run passes on 3.12 and 3.14, the full suite passes on both, and ruff, mypy and pyright are clean. With `CI=1` the profile keeps Hypothesis's own CI settings.
- **Behavior changes:** none
- **Trade-offs:** A test in this file no longer notices code that becomes slow. It hardly did: the texts are short, and the quadratic `Link` pattern passed it. messages.response-01 is the test for that.
- **Rejected:** `@settings(deadline=None)` on each test: easy to forget on the next one.

### Test

No test can show this. Run the script above, and it passes.

### Verified

Reproduced on 3.12 and 3.14. No slow path is hidden: 6,000 header texts of up to 400 pieces took 31 ms at most, and 23 repeated shapes of 60,000 characters in each of three headers stayed under 0.1 s, on both.

## Checked

- Every problem looked at here became a finding or proved wrong.
