# Examples

Bad/good pairs for the failures that account for most of the work in a
revision or an audit. Learn to see them.

## Contents

- Rationale smuggled in as contract
- Emphasis instead of a constraint
- Describing how the fact was found
- History
- A section the one-liner did not need
- Property summaries
- Comments

## Rationale smuggled in as contract

~~~py
# bad
"""Return the card with the given ID.

Buying a stored card again is `sync`'s job rather than a flag here:
this call prefers what is stored, always, which is the whole reason
the two calls are split. `entity_ttl_seconds` is how a caller
following prices says once that a row stops answering after a while.
"""

# good
"""Return the card with the given ID, preferring storage.

Reads the entity row first and requests the card from the API only
when storage holds no row satisfying the call.

Notes
-----
`sync` buys stored cards again from the API.
"""
~~~

The second says what happens and names where the other behavior lives.
The first argues for the design, which no reader can act on and no
refactor will keep true.

## Emphasis instead of a constraint

~~~py
# bad
"""**The most expensive call in the SDK.** The ordering here is
load-bearing, and deliberately so."""

# good
"""Buy every page of the catalogue.

Expansions are bought before cards, so an ID the API does not serve
raises before any page is paid for.
"""
~~~

If a constraint needs bold to land, it has not been stated.

## Describing how the fact was found

~~~py
# bad
"""``GET`` here costs no credit, measured 2026-11-11."""
"""Unharvested: no payload has been captured, so these are the forms
the game is sold in and not a list read off the API."""

# good
"""The path of the account usage endpoint."""

"""What kind of sealed product this is, as the API names it.

Notes
-----
The members are the forms the game is sold in rather than a list read
off the API. A value missing here is kept as its raw string.
"""
~~~

The date and the method of measurement belong to the reference
document, not to the symbol.

## History

~~~py
# bad
"""This was not true until the bases moved. `OR` and `NOT` were here
until the query object stopped being constructible by a caller."""

# good
"""The one operator that combines nodes rather than compares a field.

A search names its fields, which is an AND, and nothing combines two
queries.
"""
~~~

## A section the one-liner did not need

~~~py
def get_user(user_id: UserID) -> User | None:
    # bad
    """Get a user.

    Parameters
    ----------
    user_id : `UserID`
        The ID of the user.

    Returns
    -------
    `User` | `None`
        The user.
    """

    # good
    """Return the user with the given ID, or `None` if there is none."""
~~~

The `Parameters` entry restated the name. The summary already states
what is returned, including the `None` case, so `Returns` adds nothing.

## Property summaries

~~~py
@property
def remaining(self) -> int:
    # bad
    """The remaining quota."""          # noun phrase on a property
    """This property returns the remaining number of requests."""

    # good
    """Return the requests left in the current billing period."""
~~~

## Comments

~~~py
# bad: restates the code
# increment the retry counter
retries += 1

# bad: defends a choice nobody can act on
# Using a dict here because it reads more cleanly than a list of pairs.
handlers = {"GET": get, "POST": post}

# bad: says there is nothing to say
# No special handling needed.

# bad: ASCII or punctuation fill, and not to the column limit
# ---------------------- Constants ----------------------

# good: a hidden constraint the code cannot show
# Read the counts after issuing the draw so both include it.
counts = store.counts(user_id)

# good: a fact from outside the code, pointing at its one home
# The API rounds ``Retry-After`` down; see ``docs/rate-limits.md``.
await asyncio.sleep(retry_after + 1)

# good: two fillers, Title Case name, box drawing to the limit
# ── Constants ────────────────────────────────────────────────────────────────
~~~