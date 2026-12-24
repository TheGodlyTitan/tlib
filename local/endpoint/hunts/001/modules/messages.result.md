# Module: messages.result

- Stage: verified
- File: endpoint/src/endpoint/messages/result.py

## Considered

- `Response` is imported only under `TYPE_CHECKING`, so `typing.get_type_hints(Result)` raises `NameError`. Nothing resolves these hints: `engine/responses.py` `decode_body` matches `get_origin(plain) is Result` and builds it directly, before any adapter. This is how the package imports annotation-only names.
- `hash(Result(1, response))` raises `TypeError: unhashable type: 'Headers'`, although the class is a frozen dataclass. The cause is `Response`, which is unhashable itself, and `value` is often unhashable too. No caller hashes either.
- Setting a name that is not a field (`result.other = 2`) raises `TypeError` from `super()` instead of `FrozenInstanceError`, on 3.12 and 3.14. This is CPython's behaviour for `frozen=True, slots=True`. The assignment is still refused.
- `Result[int](1, response)`, `==`, `pickle`, `deepcopy` and `dataclasses.replace` all work on 3.12 and 3.14 (script run).
- The module has no docstring. The import standard marks it optional, and the class docstring says what the module holds.
- `check_response` refuses a bare `Result` but accepts `Result[Result]`. Nobody would write that, and the check is in `engine.responses`, so it is not recorded as a problem.

Every mutation tried is in `../original/modules/messages.result.md`.

## Minor

- none

## Unproven

- none
