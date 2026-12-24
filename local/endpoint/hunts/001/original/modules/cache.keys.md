# cache.keys
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 31 | Leave the method out of the key | related | caught | `test_any_part_of_a_request_gives_another_key` |
| 2 | 31 | Leave the URL out | related | caught | same test |
| 3 | 31 | Leave the parameters out | related | caught | `test_the_order_of_a_repeated_parameter_changes_a_key` |
| 4 | 31 | Leave the headers out | related | caught | `test_any_part_of_a_request_gives_another_key` |
| 5 | 29 | Do not sort the parameters | related | caught | `test_order_and_header_case_do_not_change_a_key` |
| 6 | 29 | Sort the parameters by name and value | related | caught | `test_the_order_of_a_repeated_parameter_changes_a_key` |
| 7 | 30 | Do not lower header names | related | caught | `test_order_and_header_case_do_not_change_a_key` |
| 8 | 30 | Do not sort the headers | related | caught | same test |
| 9 | 33 | Leave the body out | related | caught | `test_the_body_of_a_get_is_part_of_its_key` |
| 10 | 31 | `str(...)` of the parts, with `dict(params)`, in place of JSON | related | caught | `test_any_part_of_a_request_gives_another_key` |

## Considered and kept
- A body of `None` and an empty body give one key, though `Request` calls them different. A `GET` with either asks for the same thing.
- The body is hashed after the JSON with no separator. The JSON array ends itself, so two requests cannot run together into one input.
- The digest has no secret salt, so someone holding the store could test guesses of a weak credential against it. They would also hold every cached body. The docstring promises only "no credential in readable form".
- With a cache, a `date` in `options.params` raises a bare `TypeError: Object of type date is not JSON serializable` from `json.dumps`, outside the `try` in `exchange`. The cause is that the value is not turned into text before it gets here: entry messages.options-E1. Checked with `Client(cache=MemoryCache())` and `RequestOptions(params={"d": date(2026, 1, 1)})`. Whoever fixes that entry should check this call too.
- The `params` sort by name only is deliberate: the order of a repeated name is kept.

## Unproven
None.
