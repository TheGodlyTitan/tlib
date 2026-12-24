# params.path
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

No findings.

## Elsewhere
### params.path-E1: `Param.encoder` docstring says it applies to each item, but a path or header encoder gets the whole collection
- Verdict:   confirmed -- encoder calls rerun on 3.12 and 3.14; the same issue as params.base-02
- Final severity: low
- Owner: params.base-02
- Module:    params.base
- Severity:  low
- Problem:   `Param` says of `encoder`: "Applied to each item of a collection." This is true for `Query` only. A `Path` or `Header` encoder receives the list itself. An SDK author who trusts the docstring writes a per-item function, and it gets a list. With `f"{v:.4f}"` that raises `TypeError`; with `f"<{v}>"` the list's Python text is sent. The behaviour may be useful (an encoder can join a list), so fix the docstring, not the code.
- Evidence:  `operations/arguments.py` `encode_path` calls `spec.marker.encoder(value)` once on the whole value. Headers call `render_named(spec.wire, value, marker.render)` once. Script, run with `PYTHONPATH=snapshot/src`:
  ```python
  from typing import Annotated, Any
  from endpoint import Client, Header, Namespace, Path, Query, Response, namespace, operation
  from endpoint.testing import MockTransport

  seen = []
  def enc(v):
      seen.append(v)
      return f"<{v}>"

  class Items(Namespace[dict]):
      @operation.get("/{p}")
      def get(self, p: Annotated[Any, Path(encoder=enc)],
              q: Annotated[Any, Query(encoder=enc)] = None,
              h: Annotated[Any, Header(encoder=enc)] = None) -> dict: ...

  class Api(Client):
      HOST = "https://x.test"
      @namespace("/i")
      def c(self) -> Items: ...

  api = Api(transport=MockTransport(fallback=lambda request: Response(
      200, {"content-type": "application/json"}, b"{}", request)))
  for kw in ({"p": [1, 2]}, {"p": 1, "q": [1, 2]}, {"p": 1, "h": [1, 2]}):
      seen.clear()
      api.c.get(**kw)
      print(kw, "encoder saw", seen)
  ```
  Output:
  ```
  {'p': [1, 2]} encoder saw [[1, 2]]
  {'p': 1, 'q': [1, 2]} encoder saw [1, 1, 2]
  {'p': 1, 'h': [1, 2]} encoder saw [1, [1, 2]]
  ```
  (In the second and third lines the first `1` is the path value.) The fix is one sentence in `params/base.py`: "Applied to each item of a query collection; a path or header encoder receives the whole value."

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | None (unmutated copy) | full `tests` | passed: 1603 passed, 1 skipped | baseline |
| 1 | 19 | Return `Location.QUERY` | `tests`, `-x` | caught (`test_two_mounts_of_one_component_stay_apart`). Without `-x` the suite ran past 300 s | - |
| 2 | 19 | Return `Location.HEADER` | `tests`, `-x` | caught (`test_samples.py`) | - |
| 3 | 19 | Return `Location.BODY` | `tests`, `-x` | caught (`test_a_bound_value_satisfies_a_declared_argument`) | - |
| 4 | 19 | Return the string `'path'` | `tests`, `-x` | caught (`test_the_getting_started_example_runs`) | - |
| 5 | 17 | Remove `@property` | `tests`, `-x` | caught (`test_a_static_binding_cannot_be_rebound`) | - |
| 6 | 17-19 | Remove `location` | `tests`, `-x` | caught (`test_ratelimit.py`) | - |
| 7 | 12 | Remove `frozen=True` | `tests`, `-x` | does not import (`TypeError`), so not counted | Python forbids a non-frozen dataclass under a frozen one |
| 8 | 12 | Remove `slots=True` | full `tests` | survived | No matter: instances gain a `__dict__`, still frozen. Only memory, on a few objects made at declaration time |
| 9 | 12 | Add `eq=False` | full `tests` | survived | Equivalent: `Param`'s `__eq__` and `__hash__` are inherited, and `__eq__` still compares the class |
| 10 | 12 | Remove the `@dataclass` line | full `tests` | survived | Equivalent apart from the `__dict__` of #8: everything is inherited from `Param` |
| 11 | added | `wire_name` turns `_` into `-`, as `Header` does | `tests`, `-x` | caught (`test_ratelimit.py`) | - |
| 12 | added | `wire_name` ignores `alias` | `tests`, `-x` | caught (`test_two_parameters_may_not_share_a_wire_name`) | - |
| 13 | added | `render` ignores `encoder` | full `tests` | survived | Equivalent: a path value is encoded by `encode_path`, which reads `marker.encoder` and never calls `Path.render` |

## Considered and kept
- The name `Path` is also `pathlib.Path`. It matches `Query`, `Header` and `Body`, and it is public. Files that need both are rare and can use `import pathlib`.
- `path.py` checks nothing about its placeholder. The check needs the template, so `binding.resolve.resolve_marker` does it and raises `DefinitionError`.
- `location` is a property that returns a constant. It overrides the abstract hook on `Param`, like the other three markers.

## Unproven
None.
