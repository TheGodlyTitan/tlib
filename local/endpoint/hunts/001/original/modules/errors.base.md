# errors.base
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | Unmutated copy | `tests` | 1603 passed, 1 skipped | Baseline |
| 1 | 9 | Base `Exception` to `BaseException` | `tests -x` | Caught by `test_client.py::test_a_whole_body_of_another_type_is_refused_when_awaited` | Covered |
| 2 | 9 | Base `Exception` to `RuntimeError` | `tests -x` | Caught by `test_public_interface.py` | Covered |
| 3 | 9 | Base `Exception` to `ValueError` | `tests -x` | Caught by `test_public_interface.py` | Covered |
| 4 | 10 | Add `__init__` that drops the message | `tests -x` | Caught by `test_late_annotations.py::test_a_name_that_is_not_there_is_still_refused` | Covered |
| 5 | 10 | Add `__str__` that returns `''` | `tests -x` | Caught by `test_inventory.py::test_a_broken_declaration_is_found_without_a_call` | Covered |
| 6 | 4 | `__all__ = ()` | `tests` | Survived, 1603 passed, 1 skipped | Does not matter. Every importer names `EndpointError` (`errors/__init__.py` and the sibling error modules). `__all__` here only affects a star import of `errors.base`, and nothing does one |

## Considered and kept
- The docstring says "every error this framework raises" (also `docs/reference.md:125` and `docs/guides/errors.md:3`). A search for `raise` of built-in exceptions found these, and each is right:
  - `testing/router.py:185` raises `AssertionError`. It is a test assertion helper and its docstring says so.
  - `twin.py:78` and `:86` raise `ValueError`. It is a code generator tool, the docstring lists it, and `main` catches it.
  - `adapters/dumping.py:52-53` raise `TypeError`. It is a `json.dumps` default hook, and both adapters' `encode` turn it into `RequestEncodingError`.
  - `NotImplementedError` in `binding/declaration.py`, `clients/base.py`, `params/base.py` marks abstract methods. `messages/query.py:132` is an unreachable guard.
  - `adapters/mismatch.py` defines `Mismatch(ValueError)`. It is internal, and `StdlibAdapter` turns it into `ResponseValidationError`.

  This check covered explicit `raise` statements only. Built-in errors that escape from a call are for the review of the module that makes the call.
- `EndpointError` has no `__init__` or attributes. No caller needs shared state: `except EndpointError` (`operations/base.py:377` and `:404`, `examples/scrydex/errors.py:65`) is its whole use.
- `from __future__ import annotations` does nothing in a module with no annotations. It is a harmless header shared with the other modules.
- No entry in `elsewhere.md` is about this module.

## Unproven
None.
