# Special cases

Rules for symbols that the main coverage table does not settle.

## Contents

- Overloads
- Abstract methods and `Protocol` members
- Enums
- Deprecated symbols
- Converting Google and reST docstrings

## Overloads

Document the implementation only. The `@overload` stubs take no
docstring; tools show the implementation's docstring for every variant.
Where the return type depends on an argument, say how in `Returns`:

~~~
Returns
-------
`Card` | `list[Card]`
    One card when `card_id` is a single ID, a list in request order
    when it is a sequence.
~~~

## Abstract methods and `Protocol` members

The docstring states the contract every implementation must keep: what
it returns, what it may raise, what it must not do. An implementation
that keeps the contract unchanged takes no docstring of its own; one
that narrows it documents only the narrowing.

## Enums

The class gets a one-line noun phrase saying what the enum classifies.
A member gets a string literal beneath it only when its meaning is not
clear from its name, or when its value is a sentinel.

~~~py
class Finish(StrEnum):
    """Surface treatment of a printed card."""

    NORMAL = "normal"
    REVERSE = "reverseHolofoil"
    """Holofoil everywhere except the artwork."""
~~~

## Deprecated symbols

Put the directive between the summary and the unnamed paragraph, naming
the version and the replacement. Nothing else about the deprecation:
no reason, no history.

~~~
"""Return a card by its legacy numeric ID.

.. deprecated:: 2.1
    Use `get_card` with a `CardID` instead.
"""
~~~

## Converting Google and reST docstrings

Rewrite into this reference's layout. Keep every accurate fact; drop what
**Deletion** drops.

| Google | reST | Becomes |
|---|---|---|
| `Args:` | `:param x:` / `:type x:` | `Parameters`, type from the annotation |
| `Returns:` | `:returns:` / `:rtype:` | `Returns` |
| `Yields:` | `:yields:` | `Yields` |
| `Raises:` | `:raises X:` | `Raises` |
| `Attributes:` | `:ivar x:` | `Attributes` |
| `Note:` | `.. note::` | `Notes` |
| `Example:` | `.. code-block::` | `Examples` |
| `Warning:` | `.. warning::` | A constraint sentence, or `Notes` |

When types in the old docstring disagree with the annotation, the
annotation wins. Report the disagreement.