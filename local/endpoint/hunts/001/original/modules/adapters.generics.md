# adapters.generics
Verdict: minor changes
Verified: 2026-12-23, 9 confirmed, 2 revised, 0 rejected

Line numbers are those of `src/endpoint/adapters/generics.py`. Every fix was applied alone to a full copy of the snapshot. Each passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), ruff, and mypy. No fix depends on another.

## adapters.generics-01: A type argument written as text in a base class is never resolved
- Verdict:   revised -- reproduced on 3.12 and 3.14 with all three adapters; fix and test pass on both; no example writes a base argument as text, so low by brief.md's caller rule
- Final severity: low
- Correction: Severity only. It would be medium if a forward-named model in a base counts as ordinary use, since `StdlibAdapter` returns a dict with no error.
- Where:     `type_arguments`, line 46
- Type:      bug
- Severity:  medium
- Problem:   `class Cards(Records["Card"])` or `class CardBox(Box["Card"])` is the normal way to name a model defined later. `get_args` gives back `ForwardRef('Card')` (or `list['Card']`), and it is returned as it is. With the default `StdlibAdapter`, the caller gets a plain dict where the checker promises `Card`, with no error. Pydantic raises `PydanticUserError` and msgspec raises a bare `TypeError`. `binding.generics.type_argument` already resolves a `ForwardRef`; operations and dataclass fields do not.
- Evidence:  Script (same output on 3.12 and 3.14):

        class Records[T](Namespace[T]):
            PATH = "/r"
            @operation("GET", "/{key}")
            def one(self, key: int) -> T: ...
        class Cards(Records["Card"]): pass
        @dataclass
        class Card: id: int
        class Api(Client):
            HOST = "https://api.test"
            @namespace()
            def cards(self) -> Cards: ...
        t = MockTransport([Route.json("GET", "/r/1", {"id": 1})])
        print(Api(transport=t).cards.one(1))                        # {'id': 1}
        print(Api(transport=t, adapter=PydanticAdapter()).cards.one(1))
            # PydanticUserError: TypeAdapter[ForwardRef('Card')] is not fully defined
        print(Api(transport=t, adapter=MsgspecAdapter()).cards.one(1))
            # TypeError: Type 'ForwardRef('Card')' is not supported
        @dataclass
        class Box[T]: item: T
        @dataclass
        class CardBox(Box["Card"]): pass
        print(StdlibAdapter().convert({"item": {"id": 1}}, CardBox)) # CardBox(item={'id': 1})

- Fix:       Resolve the arguments in the module of the class that wrote them. Add `get_type_hints` to the `typing` import, and import `sys`, `SimpleNamespace` and `DefinitionError`. In the loop, use `written_arguments(owner, base)` in place of `get_args(base)`:

        def written_arguments(owner: type, base: Any) -> tuple[Any, ...]:
            """Return a base's arguments, those written as text resolved."""
            written = {str(place): given for place, given in enumerate(get_args(base))}
            scope   = vars(sys.modules[owner.__module__])
            local   = {
                each.__name__: each for each in getattr(owner, "__type_params__", ())
            }
            try:
                found = get_type_hints(
                    SimpleNamespace(__annotations__=written),
                    globalns=scope,
                    localns=local,
                    include_extras=True,
                )
            except NameError as exc:
                raise DefinitionError(
                    f"{owner.__qualname__} names a type that cannot be resolved at "
                    f"runtime: {exc}",
                ) from exc
            return tuple(found[place] for place in written)

- Trade-off: Compared Literal, Annotated, None, `tuple[()]`, `tuple[int, ...]`, Callable, ParamSpec and text forms. Only arguments holding text differ. A name that is not a module global (defined inside a function, or only under `TYPE_CHECKING`) now raises `DefinitionError`. Before, it gave unbuilt data. It raises even if no operation uses that parameter. `list["U"]`, naming the class's own parameter, now becomes `list[U]`. `type_argument` costs about 3 µs more per call (5.2 to 9.0 µs on 3.14, 4.7 to 7.5 µs on 3.12); it sits beside a network request.
- Test:      `class CardBox(Box["Card"])` and `class Listed(Box[list["Card"]])`: `type_arguments` gives `Card` and `list[Card]`. Fails now, passes with the fix.

## adapters.generics-02: A parameter passed through a generic Pydantic subclass is lost
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both
- Final severity: low
- Correction: Only for combining: with adapters.generics-01 applied, the new line is `args = written_arguments(owner, base)`, and adapters.generics-05 then zips `aligned(origin, args)`.
- Where:     `type_arguments`, lines 42-46
- Type:      bug
- Severity:  low
- Problem:   For `class Special[U](Ref[U])` on Pydantic models, the base is a real class that Pydantic made. `get_origin` cannot read it, so the link between `U` and `T` is dropped. `type_argument(Special[Card](), Ref)` raises "does not say what fills Ref[T]", although the value says it. The same code with a dataclass or plain class works. `own_parameters` already reads Pydantic's metadata for this reason; the base loop does not.
- Evidence:

        class Ref[T](pydantic.BaseModel): url: str = ""
        class Special[U](Ref[U]): pass
        type_argument(Special[Card](), Ref)
        # DefinitionError: this Special[Card] does not say what fills Ref[T]; ...

- Fix:       In the loop:

        origin = get_origin(base) or base
        args   = get_args(base)
        # Pydantic makes a class for ``Page[U]``, which `typing` cannot read.
        made = getattr(base, "__pydantic_generic_metadata__", None)
        if isinstance(base, type) and made and made["origin"]:
            origin, args = made["origin"], made["args"]
        if not issubclass(origin, declaring):
            continue
        given = dict(zip(own_parameters(origin), args))

- Trade-off: `Special[Card]` and `Listed[U](Ref[list[U]])` now resolve instead of raising. Other outputs in the probe scripts did not change. About 1 µs more per `type_argument` call.
- Test:      The script above must return `Card`. Fails now, passes with the fix.

## adapters.generics-03: A class's own parameter defaults are ignored
- Verdict:   revised -- the two errors reproduce on 3.14, but the fix as written makes `type_argument(V[int](), V)` return the default `Card` instead of `int`, with no error
- Final severity: low
- Correction: Keep the `generics.py` and `fields.py` changes, and in `binding/generics.py` `type_argument` let the written argument come first. Full tests pass on 3.12 and 3.14 with this:
  ```python
      found = parameter
      if origin is not generic:
          found = type_arguments(origin, generic).get(parameter, parameter)
      found = fill_parameters(found, given)
      if found is parameter:
          found = type_arguments(generic, generic).get(parameter, parameter)
  ```
  Add to the test: `type_argument(V[int](), V) is int`.
- Where:     `type_arguments`, lines 37-38
- Type:      contract
- Severity:  low
- Problem:   The docstring says a parameter nothing fills is absent "unless it declares a default". When `owner is declaring`, the result is always `{}`. On Python 3.13+, a component `Open[D = Card]` mounted as it is raises "which Open does not fill", and `type_argument(V(), V)` raises for `class V[D = Card]`. A subclass of either works.
- Evidence:  Python 3.14:

        class Open[D = Card](Namespace[D]):
            PATH = "/r"
            @operation("GET", "/{key}")
            def one(self, key: int) -> D: ...
        # mounted as `def bare(self) -> Open`
        o.bare.one(1)   # DefinitionError: 'Open.one' returns D, which Open does not fill
        class V[D = Card]: pass
        type_argument(V(), V)   # DefinitionError: this V does not say what fills V[D]

- Fix:       Return the defaults, and keep `declared_types` in terms of the class's own parameters (without the second part, `Page[int]` would be read as `Page[Card]`):

        # adapters/generics.py
        if owner is declaring:
            return {
                parameter: parameter.__default__
                for parameter in own_parameters(owner) if has_default(parameter)
            }

        # adapters/fields.py, declared_types
        # A class's own parameters are its caller's to fill, default or not.
        if declaring is not kind:
            hints[name] = fill_parameters(
                hint, type_arguments(kind, declaring),
            )

- Trade-off: The two errors above become working calls. Explicit `Page[int]` is unchanged (checked). A bare generic dataclass with a default is still not built; that is E1.
- Test:      `type_argument(Open(), Open) is Card`, and `convert({"item": 1}, Page[int]).item == 1` for `Page[D = Card]`. The existing suite passes with or without the `fields.py` guard, so the second assert is needed.

## adapters.generics-04: A default that names an earlier parameter is not filled
- Verdict:   confirmed -- reproduced on 3.14; fix and test pass on 3.14, and 3.12 skips the test
- Final severity: low
- Where:     `type_arguments`, lines 46-49
- Type:      bug
- Severity:  low
- Problem:   For `[A, B = list[A]]`, `Pair[int]` puts the unfilled default `list[A]` into its arguments (Python 3.13+). It is kept, so `B` still holds `A`. An operation then refuses with "returns A, which Cards does not fill", and a dataclass field silently stays a list of dicts.
- Evidence:  Python 3.14:

        @dataclass
        class DP[A, C = list[A]]: items: C
        @dataclass
        class Sub(DP[Card]): pass
        StdlibAdapter().convert({"items": [{"id": 1}]}, Sub)   # Sub(items=[{'id': 1}])
        class Recs[A, C = list[A]](Namespace[A]):
            PATH = "/r"
            @operation("GET", "/")
            def all(self) -> C: ...
        class Cards(Recs[Card]): pass
        # DefinitionError: 'Recs.all' returns A, which Cards does not fill

- Fix:       Replace the three-line default branch:

        for parameter in own_parameters(origin):
            if not has_default(parameter):
                continue
            default = parameter.__default__
            # ``Pair[int]`` writes the default of ``B = list[A]`` as it is.
            if given.setdefault(parameter, default) == default:
                given[parameter] = fill_parameters(default, given)

- Trade-off: Both cases above now build `Card`. A caller who writes an argument equal to the default, using the very same type variable as the base, would have it filled. That needs a shared old-style `TypeVar` and was not seen. Explicit arguments that differ are untouched.
- Test:      `class Cards(Pair[Card])`: `type_arguments(Cards, Pair)[B] == list[Card]`. Fails now, passes with the fix.

## adapters.generics-05: A variadic parameter shifts the arguments of those after it
- Verdict:   confirmed -- reproduced on 3.12 and 3.14 (a `str` where `Card` is declared, no error); fix and test pass on both. Rare: no variadic component is known. Also needed by adapters.fields-E1
- Final severity: low
- Where:     `type_arguments`, line 46
- Type:      bug
- Severity:  low
- Problem:   `zip` pairs parameters with arguments one to one. For `Row[*Ts, T]` filled as `Row[int, str, Card]`, `T` becomes `str`. The response is decoded as the wrong type, with no error.
- Evidence:

        class Row[*Ts, T](Namespace[T]):
            PATH = "/r"
            @operation("GET", "/1")
            def one(self) -> T: ...
        class R(Row[int, str, Card]): pass
        # with MockTransport returning {"id": 1}
        api.r.one()                # '{"id": 1}', a str
        type_arguments(R, Row)     # {Ts: int, T: str}

- Fix:       Add `TypeVarTuple` to the `typing` import, pass `aligned(origin, get_args(base))` to `zip`, and add:

        def aligned(origin: type, args: tuple[Any, ...]) -> tuple[Any, ...]:
            """Return arguments one per parameter, a variadic one's taken together."""
            parameters = own_parameters(origin)
            for place, parameter in enumerate(parameters):
                if args and isinstance(parameter, TypeVarTuple):
                    end = len(args) - (len(parameters) - place - 1)
                    return (*args[:place], args[place:end], *args[end:])
            return args

- Trade-off: `Ts` now maps to a tuple of types instead of its first type. `fill_parameters` never used that value (`tuple[*Ts]` is returned unchanged before and after). A bare `Row` base gives `{}` as before (checked; the `args and` guard is what keeps it so). No model-building caller of variadic generics is known.
- Test:      `class Cards(Row[int, str, Card])`: `T` is `Card`. Fails now, passes with the fix.

## adapters.generics-06: No test that a written argument beats a default
- Verdict:   confirmed -- mutant 5 passes the full `tests` folder and fails the proposed test (3.13+)
- Final severity: low
- Where:     `type_arguments`, line 48
- Type:      test
- Severity:  low
- Problem:   Dropping `parameter not in given` makes every default override the argument, and the suite passes. `class X(Open[int])` would be decoded as the default.
- Evidence:  Mutation 5 survives on 3.12 and 3.14. Probe with the mutant on 3.14: `type_arguments(X, Open)` is `{D: Card}` instead of `{D: int}`.
- Fix:       Add the test (3.13+ through `typing_extensions.TypeVar(default=...)`, skipped below 3.13 like the existing default test):

        D = TypeVar("D", default=Card)
        class Open(Generic[D]): pass
        class Numbers(Open[int]): pass
        assert type_arguments(Numbers, Open) == {D: int}

- Trade-off: None: test only. It passes on the unchanged module and fails on mutation 5.
- Test:      The test above.

## adapters.generics-07: No test that filling keeps Annotated metadata
- Verdict:   confirmed -- mutant 13 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `fill_parameters`, line 78
- Type:      test
- Severity:  low
- Problem:   If the metadata is replaced, the suite passes, but constraints such as `msgspec.Meta` or `pydantic.Field` on a generic return type are silently no longer checked.
- Evidence:  Mutation 13 survives on 3.12 and 3.14. With it, `-> Annotated[list[T], msgspec.Meta(max_length=0)]` under `MsgspecAdapter` returns `[Card(id=1)]`; the real module raises "Expected `array` of length <= 0".
- Fix:       Add that operation to a generic component and assert the call raises with "length <= 0".
- Trade-off: None: test only. It passes on the unchanged module and fails on mutation 13.
- Test:      As in Fix.

## adapters.generics-08: No test of the UnionType rebuild on Python 3.12
- Verdict:   confirmed -- mutant 16 passes the full `tests` folder and fails the proposed test on 3.12
- Final severity: low
- Where:     `fill_parameters`, line 83
- Type:      test
- Severity:  low
- Problem:   On 3.12, `list[T] | None` is a `types.UnionType`, which cannot be subscripted. Without the mapping to `Union`, such a return type raises `TypeError`, and the suite passes.
- Evidence:  Mutation 16 survives on 3.12 and 3.14 (on 3.14 the two are one type, so it changes nothing there). On 3.12 with the mutant: `TypeError: type 'types.UnionType' is not subscriptable`.
- Fix:       Add `def maybe(self) -> list[T] | None` to a generic component and call it on a filled subclass.
- Trade-off: None: test only. It passes on the unchanged module and fails on mutation 16 on 3.12.
- Test:      As in Fix.

## adapters.generics-09: No test that unchanged annotations are returned as they are
- Verdict:   confirmed -- mutant 15 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `fill_parameters`, lines 81-82
- Type:      test
- Severity:  low
- Problem:   Every dataclass field passes through here, `ClassVar[str]` included, which cannot be rebuilt from a tuple. Without the early return, any dataclass with a `ClassVar` fails to decode, and the suite passes.
- Evidence:  Mutation 15 survives on 3.12 and 3.14. With it: `TypeError: typing.ClassVar accepts only single type. Got (<class 'str'>,).`
- Fix:       Add:

        @dataclass
        class Tagged:
            kind: ClassVar[str] = "x"
            n: int = 0
        assert StdlibAdapter().convert({"n": 1}, Tagged) == Tagged(1)

- Trade-off: None: test only. It passes on the unchanged module and fails on mutation 15.
- Test:      The test above.

## adapters.generics-10: No test of a class with a filled base and then a bare one
- Verdict:   confirmed -- mutant 8 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `type_arguments`, line 56
- Type:      test
- Severity:  low
- Problem:   If only the last base were kept, `class Both(Typed, Bare)` (a typed component mixed with one that only adds methods) would lose its model, and the suite passes.
- Evidence:  Mutation 8 survives on 3.12 and 3.14.
- Fix:       Add:

        class Base[T]: pass
        class Typed(Base[int]): pass
        class Bare(Base): pass
        class Both(Typed, Bare): pass
        assert list(type_arguments(Both, Base).values()) == [int]

- Trade-off: None: test only. It passes on the unchanged module and fails on mutation 8.
- Test:      The test above.

## Elsewhere
### adapters.generics-E1: A generic dataclass used bare ignores its parameter default
- Verdict:   confirmed -- covered by adapters.fields-04, which reproduces it and fixes it
- Final severity: low
- Owner: adapters.fields-04
- Module:    adapters.fields
- Severity:  low
- Problem:   `member_types` fills parameters only from `get_args(target)`, and `fill_type` turns the rest into `Any`. For `@dataclass class Page[D = Card]: item: D`, a response declared `-> Page` leaves `item` as a dict (Python 3.13+). A subclass `class Q(Page)` does build `Card`.
- Evidence:  Python 3.14: `StdlibAdapter().convert({"item": {"id": 1}}, Page)` gives `Page(item={'id': 1})`; with `Q` it gives `Q(item=Card(id=1))`.

## Mutations
The unchanged copy passed first (1603 passed, 1 skipped on 3.14; 1601 passed, 3 skipped on 3.12). "All" is the whole `tests` folder, with `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 37 | `owner is declaring` return removed | all, 3.14 and 3.12 | survived | Equivalent: no base of `declaring` is a subclass of it, so the loop gives `{}` |
| 2 | 42 | `__orig_bases__` ignored | all, 3.14 | caught | |
| 3 | 45 | unrelated base not skipped | all, 3.14 and 3.12 | survived | Equivalent: an unrelated base reaches no `declaring` and adds nothing |
| 4 | 49 | defaults not collected | all, 3.14 | caught | |
| 5 | 48 | default overrides the argument | all, 3.14 and 3.12 | survived | -06 |
| 6 | 52 | indirect arguments not filled | all, 3.14 | caught | |
| 7 | 56 | later base wins | all, 3.14 and 3.12 | survived | Differs only when two bases fill one parameter differently, which is inconsistent typing |
| 8 | 56 | only the last base kept | all, 3.14 and 3.12 | survived | -10 |
| 9 | 66 | unfilled TypeVar becomes None | all, 3.14 | caught | |
| 10 | 72 | bare generic class not filled | all, 3.14 | caught | |
| 11 | 72 | bare class always subscripted | all, 3.14 | caught | |
| 12 | 73 | Literal check removed | all, 3.14 and 3.12 | survived | Equivalent: literal values come back unchanged, so the annotation is returned as it was |
| 13 | 78 | Annotated metadata replaced | all, 3.14 and 3.12 | survived | -07 |
| 14 | 77 | Annotated branch removed | all, 3.14 and 3.12 | survived | Same result for ordinary metadata; differs only if metadata is itself a TypeVar or generic class |
| 15 | 81 | unchanged check removed | all, 3.14 and 3.12 | survived | -09 |
| 16 | 83 | UnionType not mapped to Union | all, 3.14 and 3.12 | survived | -08 |
| 17 | 92 | non-type guard removed in `own_parameters` | all, 3.14 and 3.12 | survived | Only generic `type` aliases have `__parameters__` without an origin, and their parameters are their own, so none is ever in `filled` |
| 18 | 95 | Pydantic metadata ignored | all, 3.14 | caught | |
| 19 | 97 | `__parameters__` ignored | all, 3.14 | caught | |
| 20 | 103 | `has_default` always False | all, 3.14 | caught | |
| 21 | 103 | `has_default` ignores the result | all, 3.14 | caught | |

## Considered and kept
- `own_parameters` reads Pydantic's private-looking `__pydantic_generic_metadata__`: `typing` does not see these parameters, and mutation 18 shows the need.
- `has_default` uses `getattr`: `TypeVar.has_default` does not exist on 3.12.
- The Literal and Annotated branches: they state that values and metadata are not types. Removing them changes little (mutations 12, 14) and saves two lines each.
- A bare generic class is filled when it shares a `TypeVar` with the component (line 72): `binding.generics.open_parameters` counts exactly these.
- `type_arguments` is not cached: its two repeated callers cache their results, and `type_argument` takes microseconds.
- `fill_parameters` and `fields.fill_type` look alike but differ on purpose: one keeps an unfilled parameter so it can be reported, the other turns it into `Any`.

## Unproven
- Two bases that each fill a different parameter of one generic ancestor are not combined: the first base's unfilled `U -> U` entry hides the second's value. No realistic, type-checker-accepted declaration was found that does this. A real SDK shape using it would settle it.
- A default written as text (`TypeVar("D", default="Card")`, or `[D = "Card"]`) is probably left unresolved, like -01, since the fix there resolves only written base arguments. Not run.
- `fill_parameters` leaves `Callable[[T], int]` and `tuple[*Ts]` unfilled. No response or field type that would be decoded was found that needs them.
