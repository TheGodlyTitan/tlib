---
id: CONTRACT-0054
title: "`Param.alias` docstring is false for `Header`"
type: contract
severity: low
status: fixed
where: "src/endpoint/params/base.py:19-54"
symbol: "Param"
files:
  - "src/endpoint/params/base.py"
depends: []
after: []
known_as:
  - "HUNT-001/params.base-03"
question: ""
answer: ""
note: ""
commits:
  - "1e7805f4672c5e5fa1393c0c8fa870262ebc43c5"
duplicate_of: ""
---

## Problem

`Param` documents `alias` as "`None` uses the parameter name unchanged." `Header` inherits the attribute but changes underscores to hyphens. `Header`'s own docstring ("Marks an argument as a request header.") does not say so. A reader of `help(Header)` and its base would expect `if_match` to be sent as `if_match`. Only the `wire_name` method docstring and `docs/operations.md` give the real rule.

## Evidence

Script run against the snapshot:
```python
from endpoint import Header, Param
print(Param.__doc__.split("alias : ")[1].split("encoder")[0].strip())
print("Header().wire_name('if_match') ->", Header().wire_name("if_match"))
print("Header.__doc__ ->", Header.__doc__)
```
```
`str` | `None`
    The wire name, where it differs from the Python parameter name.
    `None` uses the parameter name unchanged.
Header().wire_name('if_match') -> if-match
Header.__doc__ -> Marks an argument as a request header.
```
One possible wording in `params/base.py`: "`None` uses the parameter name; `Header` sends its underscores as hyphens."

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/base.py:18-54`:

```python
@dataclass(frozen=True, slots=True)
class Param:
    """Base marker describing where one argument goes and under what name.

    Attributes
    ----------
    alias : `str` | `None`
        The wire name, where it differs from the Python parameter name.
        `None` uses the parameter name unchanged.
    encoder : `Callable[[Any], str]` | `None`
        Renders one value as text, where the default rendering is not
        what the API reads. Applied to each item of a collection.
        Ignored for a body, which a codec encodes.
    """

    alias:   str | None                  = None
    encoder: Callable[[Any], str] | None = field(default=None, kw_only=True)

    @property
    def location(self) -> Location:
        """Return the request component this marker targets.

        Every concrete marker overrides this; the base raises because a
        bare `Param` names no destination.
        """
        # style: ignore[property-io] -- an abstract hook, not I/O
        raise NotImplementedError

    def wire_name(self, python_name: str) -> str:
        """Return the name to send `python_name` under."""
        return self.alias or python_name

    def render(self, value: object) -> str:
        """Return one scalar as the text this marker sends."""
        if self.encoder is not None:
            return self.encoder(value)
        return query_scalar(value)
```

## Context

- **Callers:** `Param` is used at `endpoint/src/endpoint/binding/argument.py:40`, `endpoint/src/endpoint/binding/resolve.py:134`, `endpoint/src/endpoint/binding/resolve.py:201`, `endpoint/src/endpoint/binding/resolve.py:225`, `endpoint/src/endpoint/binding/resolve.py:231`, `endpoint/src/endpoint/binding/resolve.py:233`, `endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/header.py:14` and 2 more places. Found by searching for the name.

Legacy HUNT-001/params.base-03 · local/endpoint/hunts/001/findings.md:338 · local/endpoint/hunts/001/modules/params.base.md:281

`endpoint/src/endpoint/params/base.py:19-54`. `Param` docstring

Baseline e69ba4588b2f. Recorded outcome fixed. See combined finding, see original/elsewhere.md, trace.md:257. Raised -, verdict -, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 1e7805f.

## Fix

**The verifier's correction. It wins over the first proposal:**

In `params/base.py`, under `alias`: "`None` uses the parameter name; `Header` sends its underscores as hyphens." Applied with the batch; the suite passes.

## Test

See the correction or evidence above for the test, if one was written.

## Verified

confirmed -- `help(Param)` says the name is unchanged and `Header` changes it; no params.base finding covers this

First reported as params.header-E1, from `params.header`.
