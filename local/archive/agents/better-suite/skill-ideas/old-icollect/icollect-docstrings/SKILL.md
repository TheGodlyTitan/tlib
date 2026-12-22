---
name: icollect-docstrings
description: >
  Write, update, or review docstrings in iCollect. Use whenever 
  a class, method, or function is created or changed and needs 
  a docstring, and when the user asks to add, fix, audit, or
  update docstrings, including across the whole codebase.
---

# iCollect Docstrings

A docstring carries three things: the purpose of the object, the
behavioral contract a caller depends on, and any constraint the code
does not make obvious. It never retells the source, never walks through
the implementation, and never argues for a design.

Write the fewest words that say those things clearly. A one line
docstring is the normal outcome, not a shortfall.

## Scope

- **Owns:** whether an object gets a docstring, what belongs inside it,
  and where a fact goes when it does not belong there.
- **Does not own:** the sentences themselves, the column and layout
  rules for code, or the annotations.

## Workflow

1. **Read the object.** The signature, the annotations, the body. For a
   class, read `__init__` and the public methods too. If a docstring
   already exists, start at **Revising**.
2. **Check it needs one.** **Coverage** decides.
3. **Write the summary.** One imperative sentence. This is the entire
   docstring unless step 4 finds something.
4. **Add a section only if a caller gets it wrong without it.** A
   constraint, a unit, a sentinel, a `None` or empty case, a contract
   exception. Take sections one at a time, only from the closed list in
   **Sections**, and only for the entries carrying such a note. If
   nothing qualifies, the docstring stays one line.
5. **Cut.** Run **Deletion** over every line you wrote. A fact that
   survives deletion but has no home here goes through **Placement**.
6. **Check** against **Validation**.

Verify every claim against the code as you write it: accepted and
returned types, `None` and empty cases, raised exceptions, how callers
use it. Leave out anything you cannot confirm.

## Coverage

| Member            | Rule
|-------------------|-----
| Module            | When the module holds a rule that is not any one object's: an import constraint, an ordering, a boundary the package enforces. House style is `Title`, a `~~~~` underline, then prose. Never a listing of the file's own contents
| Package `__init__`| The same test. Most have one
| Class             | One line always. A section only by step 4
| `enum.Enum`       | One line plus its section; see **References**
| `commands.Cog`    | One line plus its section; see **References**
| `ui.View`         | One line plus its section; see **References**
| `DeclarativeBase` | One line plus its section; see **References**
| `__init__`        | Never. Parameters go in the class docstring
| Method / Function | Always; one line is usually enough
| `@property`       | One line, unless the name says it all (`id`, `name`)
| Private (`_name`) | Only when the logic is non-obvious
| Dunder Method     | Only when the semantics are non-standard or domain-specific
| Type Alias        | Only when the role, units, or invariants aren't clear from the name
| Class attribute / `ClassVar` | When it carries a unit, a ceiling, or a behavior a reader could get wrong. One line, as a string beneath the assignment
| Module constant   | The same test and the same form, if it is exported

```py
TIMEOUT = 300
"""Seconds before the view times out due to inactivity."""
```

A missing docstring costs less than one that repeats the signature.

## Sections

The list is closed. These are the only headings a docstring may carry,
in this order, each separated by one blank line:

```
Summary line.

Unnamed paragraph.                                           # if needed

Attributes / Members / Commands / Components / Relationships / Constraints
Parameters
Returns  |  Yields
Raises
```

**Never write a heading of your own.** A fact big enough to want its own
heading is not a docstring fact. "Why the status comes first", "One
player, start to finish", "The order of the guards": each of these is
either one sentence of the unnamed paragraph, a comment at the statement
it constrains, or a line in the package `README.md`. Adding the heading
is what turns a contract into an essay.

The unnamed paragraph holds purpose and contract only, in a sentence or
two. It is not a home for the walkthrough the heading would have
introduced.

Never emit an empty section.

### Parameters

Only the entries that need a note: a constraint, a sentinel, a unit, a
default whose value matters, a cascade. The signature already carries
the rest. Use the exact parameter name and describe its role, never its
type. If every entry would end in the same clause, state that clause
once in the unnamed paragraph and drop it from the entries.

```
Parameters
----------
secret : `bool` | `None`
    Filter by secret status. Pass `None` to skip the filter.
limit : `int`
    Maximum number of results to return. Defaults to 25.
```

### Returns / Yields

What the value represents, plus any boundary a caller could get wrong:
`None` cases, empty collections, sentinels. `Yields` for generators and
async generators.

```
Returns
-------
`Card` | `None`
    The matching card, or `None` if not found.
```

```
Yields
------
`Card`
    Each matching card, in ascending ID order.
    Yields nothing if no cards match.
```

### Raises

Only exceptions that are part of the contract: validation failures,
domain-rule violations, lookup errors a caller is expected to handle.
Give the condition for each. Skip what merely propagates from
SQLAlchemy, discord.py or the filesystem, and skip any condition that
cannot happen unless something else is already a bug.

```
Raises
------
`PlayerNotFoundError`
    If no player exists with the given ID.
`EmptyPoolError`
    If the pool holds no print with positive odds.
```

### Attributes

Public attributes, under the `Parameters` rule and in the same format.
A constructor parameter that is also public state belongs here; one
that is consumed and never exposed belongs under `Parameters`.

```
Attributes
----------
print_odds : `PrintOdds`
    Every print held, mapped to its final odds.
```

## Deletion

Delete any line that fails one of these.

| Test | Fails when
|------|-----------
| **Can a reader act on it?** | Knowing it changes nothing they would do. Rationale, step lists and implementation tours fail here
| **Is it still true next year?** | It describes what the code used to be, what it was compared against, or what was considered and rejected
| **Is this the narrowest scope that holds it?** | It constrains one statement or one method and sits on the class instead
| **Is it written anywhere else?** | The signature, the annotations, a sibling docstring or a `README.md` already says it

"Counts are read after the issue so both include this draw" survives:
it tells a maintainer what breaks. "We chose a select because a button
would crowd the row" does not. The decision is made and the reader can
do nothing with it.

Stop at the first of these:

- Every constraint, boundary and contract exception is stated.
- The next sentence starts "the reason", "rather than", "the
  alternative", "this used to", "which is why", or "it also".
- The docstring is longer than the body and the body is short.
- You are reaching for a heading that is not in **Sections**.

Then re-read once and delete any sentence a behavior-preserving
refactor would not change.

## Placement

Where a fact goes when the docstring is the wrong home.

| Fact | Goes
|------|-----
| Why two adjacent statements are in this order, why a comparison is `>=`, why a field is set before `super().__init__`, why this number | A `#` comment at that line
| How a subsystem fits together, a write order spanning classes, a flow across modules | The package `README.md`, or `docs/`
| A convention holding across several classes | The package `README.md` or `CLAUDE.md`
| What the code used to be, what was rejected, why a design won | Nowhere

A comment that points at a docstring for the real explanation means the
explanation is at the wrong scope. Move it to the comment and delete the
prose. And nothing at all for: what the next line does, a restatement of
a name, or a header over a single statement.

## Mechanics

- **Quotes.** A docstring that fits on one line keeps both `"""` on that
  line. Anything longer puts the summary on the opening line, indents
  the body, and closes with `"""` alone on its own line.
- **Summary.** One sentence, capitalized, imperative, ending in a
  period: `"""Return a single card by ID."""`, never `"""This function
  returns..."""`.
- **Wrapping.** Wrap at 80 columns counting indentation. Never past.
- **Types.** Backtick every type, builtins included: `` `int` ``,
  `` `CardID` ``, `` `list[Card]` ``, `` `dict[CardID, float]` ``.
  Unions use `|` (`` `Card` | `None` ``), never `Optional` or `Union`.
- **Defaults.** No `, optional` suffix. Mention a default only when the
  value itself matters ("Defaults to 25.").
- **Underlines.** Exactly the length of the header. `Parameters` gets
  ten dashes, `Returns` gets seven.
- **Async.** Don't mention it; the signature shows it, and `Returns`
  describes the awaited value, never a coroutine. Mention it only where
  it changes what a caller must do: call ordering, concurrency limits,
  session lifetime.

A type alias takes a summary line and nothing else, directly beneath the
statement, as a noun phrase rather than an imperative:

```py
type PrintOdds = dict[PrintID, float]
"""Final odds per print, summing to 1.0."""
```

Say what a mapping's key and value mean when the types don't, and state
units or invariants the type system cannot. If an alias needs more than
one line, it probably wants to be a class.

## References

| Task | Read
|------|-----
| Documenting an enum, a cog, a UI view, or a SQLAlchemy model | `references/class-types.md`

Those four add one section each. No other type adds anything; if one
seems to need a new section, flag it instead of inventing it.

## Revising

Compare the docstring against the current implementation first.

- **Keep what is accurate**, even in a style you would not have chosen.
  When the code changed, touch only the lines that change with it. When
  the task is an audit, bring the whole docstring into line.
- **Fix what contradicts the code.** The implementation is the source of
  truth, unless the task is to change the behavior.
- **Add** an undocumented exception, an unstated `None` case, an
  empty-collection guarantee.
- **Cut** restated signatures, implementation steps, speculation, and
  references to renamed or deleted objects.
- **Cut every heading not in Sections.** Keep anything under it that is
  a live constraint, as one sentence or as a comment at the line it
  governs, and delete the rest. Report what you cut.
- **Never change the implementation** to make it easier to document. If
  the code is the problem, say so in your report.

## Validation

- [ ] Every claim is verified in the code; nothing is invented.
- [ ] Summary is one imperative sentence, capitalized, ending in a period.
- [ ] Every heading is from **Sections**; none was invented.
- [ ] No section, sentence or entry a caller could do without.
- [ ] Nothing restates the name, signature or annotations.
- [ ] Boundary cases stated: `None` conditions, empty collections, sentinels.
- [ ] `Raises` lists only exceptions a caller can act on, each with its condition.
- [ ] No history, no rejected approach, no design argument, no walkthrough.
- [ ] Every fact is at the narrowest scope that holds it, and appears once.
- [ ] Types backticked, unions written with `|`, underlines length-matched,
      prose wrapped at 80 and never past.
- [ ] Domain terms (Card, Print, Set, Expansion, Series, Player, Copy, pity,
      draw) used with their established meanings.
- [ ] It survives a behavior-preserving refactor unchanged.
