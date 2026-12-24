# binding.generics
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/generics.py`.

## binding.generics-01: `type_argument` lets a raw `AttributeError` escape for a dotted name
- Verdict:   revised -- reproduced on 3.12 and 3.14; the fix alone passes, but with adapters.generics-01 applied the base-class case still raises AttributeError, from `written_arguments`
- Final severity: low
- Correction: In adapters.generics-01's `written_arguments`, catch `(NameError, TypeError, AttributeError, SyntaxError)`, not `NameError`. Write the tuple there: `UNRESOLVED` lives in `binding`, which `adapters` may not import. Keep this fix too, for an instance made as `StructLink["sys.Nowhere"]()`, and add that case to the test.
- Where:     `type_argument`, lines 82-89
- Type:      bug
- Severity:  low
- Problem:   `class Dotted(Link["models.Nowhere"])` names a type that is not there. The docstring promises `DefinitionError`. Only `NameError` is caught, so a missing attribute raises `AttributeError`. `binding/hints.py` already lists what evaluating an annotation raises, as `UNRESOLVED`. The fix proposed in adapters.generics-01 also catches only `NameError`, so it should use `UNRESOLVED` too.
- Evidence:  Same on 3.12 and 3.14:

        @dataclass
        class Link[T]: url: str
        class Dotted(Link["sys.Nowhere"]): pass
        type_argument(Dotted("/"), Link)
        # AttributeError: module 'sys' has no attribute 'Nowhere'
- Fix:       Use `UNRESOLVED`:

        from .hints import (
            NamedAnnotation,
            UNRESOLVED,
        )
        ...
                except UNRESOLVED as exc:
- Trade-off: The only change in output is the exception class for names that already failed. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.
- Test:      In `tests/test_references.py`, a `Dotted(StructLink["sys.Nowhere"])` case beside `test_a_name_that_leads_nowhere_is_refused`. With the fix the script above gives `DefinitionError`.

## binding.generics-02: Nothing tests that a class with two type parameters is refused
- Verdict:   confirmed -- mutant `< 1` passes the full `tests` folder and fails the test; the test passes on 3.12 and 3.14, also with every adapters.generics fix applied
- Final severity: low
- Where:     `type_argument`, line 69
- Type:      test
- Severity:  low
- Problem:   With `!= 1` weakened to `< 1`, a two-parameter class reaches `[parameter] = own_parameters(generic)` and raises a bare `ValueError`. The whole suite still passes.
- Evidence:  Mutation 9 survived the full `tests` folder. The test below passes on the unchanged source and fails under the mutation.
- Fix:       Add the test.
- Trade-off: None: test only. Checked that it passes on 3.12 and 3.14.
- Test:      In `tests/test_references.py`:

        @dataclass
        class Pair[A, B]:
            a: int = 0


        def test_a_class_with_two_parameters_is_refused():
            with pytest.raises(DefinitionError, match="one type parameter"):
                type_argument(Pair[int, str](), Pair)

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 69 | `not isinstance(value, generic) or` to (removed) | related | caught | - |
| 9 | 69 | `!= 1` to `< 1` | related, then `tests` | survived | binding.generics-02 |
| 10 | 79 | `get(parameter, parameter)` to `get(parameter)` | related | caught | - |
| 11 | 80 | `found = fill_parameters(found, given)` to `pass` | related | caught | - |
| 12 | 81 | `if isinstance(found, ForwardRef):` to `if False:` | related | caught | - |
| 13 | 85 | `except NameError as exc:` to `except KeyError as exc:` | related | caught | - |
| 14 | 92 | `if open_parameters(found, ()):` to `if False:` | related | caught | - |
| 15 | 111 | `if isinstance(origin, type):` to `if False:` | related | caught | - |
| 16 | 116 | `metadata and metadata["args"] and` to `metadata and` | related | caught | - |
| 17 | 116 | `and issubclass(klass, generic)` to (removed) | related, then `tests` | survived | Needs two generic Pydantic bases with the other one first. Too rare to test. |
| 18 | 117 | `return metadata["origin"], metadata["args"]` to `return klass, metadata["args"]` | related | caught | - |
| 19 | 127 | `if isinstance(annotation, TypeVar):` to `if False:` | related | caught | - |
| 20 | 133 | `if name in declared` to (removed) | related | caught | - |
| 21 | 133 | `if name in declared` to `if False` | related | caught | - |
| 22 | 135 | `if origin is Literal:` to `if False:` | related, then `tests` | survived | Equivalent: `Literal` values hold no type parameters. |
| 23 | 138 | `given[:1] if origin is Annotated else given` to `given` | related, then `tests` | survived | Equivalent for real metadata, which holds no type parameters. |

## Considered and kept
- The `ForwardRef` branch looks up the name in the module of the value's class. For a base written in another module this is the wrong module. That is the cause adapters.generics-01 fixes at its source, so it is not repeated here.
- `named_arguments` reads `__pydantic_generic_metadata__`, which is private to Pydantic. Pydantic offers no public way, and `test_a_pydantic_model_keeps_it` would show a change.
- A generic Pydantic subclass that passes its parameter on loses it: known as adapters.generics-02.
- `type_argument` reads class defaults only through `type_arguments`: known as adapters.generics-03.

## Unproven
- `open_parameters` does not open a `type` alias that takes no arguments. `class R[T](Namespace[T]): type Rows = list[T]` with `-> Rows` returns untyped data on 3.12 and 3.14 instead of building `T` or refusing. A `type` statement that uses the outer class's parameter may be refused by type checkers. Running mypy and pyright on it would settle whether anyone can write it.
- `open_parameters` does not look inside `Unpack[Ts]` or `Callable[[T], int]`. No response model of that shape was found.
