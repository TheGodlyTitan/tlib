# Docstring and comment writing

A docstring carries three things: the purpose of the object, the
behavioral contract a caller depends on, and any constraint the code
does not make obvious. It never retells the source, never walks through
the implementation, and never argues for a design.

A comment carries one thing: what the code cannot show.

Write the fewest words that say those things clearly. A one-line
docstring is the normal outcome, not a shortfall.

A **trailing** comment splits between two references: its text is this
one's, the width of the line it sits on is `references/layout.md`'s,
because that is a code line. See **Wrapping**.

## References

Load these only when the task needs them.

| File | Read when |
|---|---|
| `references/docs/examples.md` | Revising or auditing existing docstrings, writing comments, or unsure whether a sentence is contract or rationale. Holds the bad/good pairs. |
| `references/docs/special-cases.md` | The symbol is an overload, abstract method, `Protocol` member, enum, deprecated API, or the file uses Google or reST style. |
| `references/docs/audit.md` | The task covers more than one module, or asks you to prove the code did not change. |
| `scripts/astcheck.py` | Proving code is unchanged after docstring edits. |
| `scripts/ranges.py` | Listing every docstring and comment block in a file with exact line ranges, before patching by range. |
| `scripts/rep.py` | Applying many line-range replacements to one file in one pass. For a few edits, the editor's string-replace tool is safer. |
| `scripts/lint_docs.py` | Checking docstrings and comments for column width, banner form, dashes, bold, banned markers, broken file links and banned wording. |
| `scripts/test_lint_docs.py` | The self-check for `lint_docs.py`. Run `python -I scripts/test_lint_docs.py` after editing a check. |

## Workflow

### Docstrings

1. **Read the object.** The signature, the annotations, the body. For a
   class, read `__init__` and the public methods too. If a docstring
   already exists, start at **Revising**.
2. **Check it needs one.** **Coverage** decides.
3. **Write the summary.** One sentence, in the mood **Mechanics** gives
   for that kind of symbol. This is the entire docstring unless step 4
   finds something.
4. **Fill the sections.** Take entries only from the closed list in
   **Sections**, and only where a caller would get it wrong without
   one. When `Parameters`, `Returns`/`Yields` or `Raises` has a
   qualifying entry, write it before adding any unnamed-paragraph
   prose. If nothing qualifies, the docstring stays one line.
5. **Cut.** Run **Deletion** over every line you wrote. A fact that
   survives deletion but has no home here goes through **Placement**.
6. **Check** against **Validation**.

### Comments

1. Read the statement the comment sits on and the lines around it.
2. Ask what a careful reader could not learn from the code: a
   non-obvious reason, a hidden constraint, a fact from outside the
   code. If there is nothing, write no comment, or delete the one there.
3. Write it in one line where one line is correct. Put it directly above
   the statement it governs, not above the block.

Verify every claim against the code as you write it: accepted and
returned types, `None` and empty cases, raised exceptions, defaults.
Leave out anything you cannot confirm. **Never change the
implementation to make it easier to document.** If the code is the
problem, say so in your report.

## The rules

These are the content rules. Layout lives in **Mechanics**, what to
document lives in **Coverage**, and what each section holds lives in
**Sections**.

| Applies to | Concern | Rule |
|---|---|---|
| Docstring | Purpose | Describe the contract: inputs, outputs, errors and side effects. Put the reason for a choice in a comment beside the code, or in the commit message. |
| Docstring | Audience | Write for callers. Never describe a symbol by how tests or reviewers use it. |
| Docstring | Summary line | Always a complete sentence saying what the code does, returns, or is. Links go in `Notes`. |
| Docstring | Section entries first | A qualifying `Parameters`, `Returns` or `Raises` entry outranks unnamed-paragraph prose. Leave prose out before you leave a qualifying entry out. |
| Docstring | One-line summaries | A one-line docstring whose summary already states what is returned needs no `Returns` section. |
| Docstring | One symbol per docstring | A docstring covers only the symbol it is attached to. Each constant gets its own. |
| Docstring | Units | Give units for every numeric parameter, return value and constant: seconds, bytes, items, requests. |
| Docstring | Errors | Put failure conditions in `Raises` as facts, without blaming or lecturing the caller. |
| Docstring | Guarantees | State a guarantee as a plain promise, "Never raises.", without saying how bad breaking it would be. |
| Docstring | Scope | Describe only the thing being documented. Do not describe other modules or name the code that calls this one. |
| Docstring | Behavior it doesn't have | Say what the code does. Add a "does not" only where a caller would reasonably expect the opposite. |
| Docstring | Rejected alternatives | Do not list them. |
| Docstring | Limitations | List known limitations in `Notes`, one plain line each, without advice. |
| Docstring | Generated descriptions | Before deletion or revision, follow `references/docs/audit.md` and `scripts/check_schemas.py`. Remove only genuinely redundant text. Preserve semantic meaning, business context, constraints, agent instructions and external or tool contracts. Record exceptions. Require explicit description approvals and unchanged validation, serialization and all other schema properties. This rule takes precedence. |
| Docstring | Model fields | Do not restate a model's fields one per entry. Give an `Attributes` entry only to a field carrying a unit, a sentinel, a default that matters, or a meaning its name does not give. |
| Docstring | Repeated parameters | The same parameter on several methods gets the same short contract on each. The long explanation lives once, on the symbol that owns the behavior, and the entries do not point at it: an entry is a contract read at the call site, not an explanation. |
| Docstring | A fact a public callable and a private helper share | The public symbol states the one-line contract. The private helper keeps the mechanism. Neither points at the other. |
| Docstring | Document pointers | A pointer to a reference document goes in `Notes`, naming the file in double backticks. Never link to a file the tree does not hold. |
| Both | Future work | Keep plans and "if this ever..." advice out of docstrings. Use a `TODO:` comment or an issue. |
| Both | Markers | Only `TODO`, `FIXME`, `NOTE`. No project-specific tags. |
| Both | Plain language | Plain sentences that make sense on the first read. No metaphors, no clever phrasing. |
| Both | Emphasis | State the constraint. Never tell the reader it matters: no "the point", "load-bearing", "deliberately", "on purpose", no bold. |
| Both | Facts another symbol controls | Name the symbol instead of repeating its current value. |
| Both | Facts about external systems | State a third party's behavior once, in one place, with a link to the reference. Point at it from everywhere else. |
| Both | Volatile measurements | A number read off a third-party system belongs in the reference document, not in a docstring. |
| Both | Repeating an explanation | Explain a behavior once, where it lives, and point at it from everywhere else. |
| Both | Invariants | Document a constraint at the code that has to keep it. Elsewhere, point at it in one line. |
| Both | Change history | Never refer to earlier versions: no "now", "no longer", "this removes", "used to". Describe how it works today. |
| Both | How a fact was verified | State the fact without saying how it was confirmed, chosen or observed. |
| Comment | Purpose | Explain only what the code cannot show: a non-obvious reason, a hidden constraint, or a fact from outside the code. |
| Comment | Defending choices | Do not argue for layout, style, log levels or similar. Leave the argument out. |
| Comment | Restating the code | Leave it out. |
| Comment | Nothing to say | Do not write a comment saying there is nothing to add. Delete it. |
| Comment | Pointers | A comment points at a reference document by naming the file. |
| Comment | The same comment in sibling modules | Keep the explanation in the one place that owns it -- a reference document, or the module the declaration comes from -- and reduce every copy to a plain `# Label` banner or to nothing. |
| Comment | Section banners | A banner over a group of declarations is box-drawing filled to the doc limit. See **Section banners** below. |
| Comment | Length | As short as it can be while staying correct. One line is usually enough. |

### When two rules collide

Apply them in this order:

1. **Accuracy.** Never write something the code does not do.
2. **Qualifying section entries.**
3. **No lost information.**
4. Everything else.

Record every conflict and its resolution where the task says to. If the
task names no place, list them at the end of your report, one line each.

## Coverage

A symbol is **public** when `references/naming.md` says it is: only
names in the **top-level** package's `__all__`. A module's own
`__all__` lists what it exports to the rest of the package, not what is
public. Everything else is backend -- documented to the same standard,
but not part of the advertised interface.

| Member | Rule |
|---|---|
| Module | Only when the module establishes a purpose, constraint, convention, boundary or behavior that its filename and members do not already give. Never a listing of its contents. |
| Package `__init__` | The same test. Document package-level responsibilities, public-API conventions or boundaries when meaningful; omit otherwise. |
| Class | One line always, even when the name seems clear: a bare name rarely says what an enum classifies or what a model represents. A section only by step 4. |
| Class `__init__` | Never by default. Constructor parameters belong in the class docstring's `Parameters`. |
| Method / function | Always; one line is usually enough. |
| `@property` | One line, unless the name says it all (`id`, `name`). |
| Private (`_name`) | Only when the logic is non-obvious. |
| Dunder method | Only when the semantics are non-standard or domain-specific. |
| Nested function | Only when its behavior is not obvious from the enclosing docstring. Always when the enclosing callable returns it or hands it to a framework: whoever calls it then has the enclosing docstring out of view. |
| Type alias | Only when the role, units or invariants are not clear from the name. |
| Class attribute / `ClassVar` | When it carries a unit, a ceiling, or a behavior a reader could get wrong. One line, as a string literal beneath the assignment. |
| Module constant | Every public constant gets one, in the same form. |
| Dataclass, `TypedDict` or model field | In the class docstring's `Attributes`, under the **Model fields** rule. Never a string literal beneath the field. |

```py
TIMEOUT = 300
"""Seconds before the view times out due to inactivity."""
```

Outside the always-documented members above, a missing docstring costs
less than one that repeats the signature.

## Sections

This is the numpydoc layout with a few sections dropped. The list is
closed. These are the only headings a docstring may
carry, in this order, each separated by one blank line:

~~~
Summary line.

.. deprecated:: 2.1                      # only on a deprecated symbol
    Use `new_name` instead.

Unnamed paragraph.                       # contract and purpose only

Parameters
Attributes                               # classes only
Returns  |  Yields
Raises
Warns
Notes
Examples
~~~

Not used: `Receives`, `Other Parameters`, `Warnings`, `References`,
`Methods`, `See Also`. A fact that would go under one of them goes in `Notes` or
nowhere.

**Never write a heading of your own.** A fact large enough to want one
is not a docstring fact. "Why the status comes first", "Usage", "Quick
start", "Options": each is either one sentence of the unnamed
paragraph, a comment at the statement it constrains, or a line in the
package `README.md`. Adding the heading is what turns a contract into an
essay.

Never emit an empty section.

### Parameters

Only entries that need a note: a constraint, a sentinel, a unit, a
default whose meaning the signature does not show, a cascade. The
signature already carries the rest. Use the exact parameter name, and
describe its role, never its type. If every entry would end in the same
clause, state that clause once in the unnamed paragraph and drop it from
the entries. Parameters that share one contract share one entry.

~~~
Parameters
----------
secret : `bool` | `None`
    Filter by secret status. `None` skips the filter.
timeout : `float` | `None`
    Seconds to wait for a response. `None` waits indefinitely.
low, mid, high : `float` | `None`
    The quote itself, in `currency`. `None` where the marketplace
    reported no figure.
~~~

### Attributes

Public attributes, under the `Parameters` rule and in the same format. A
constructor parameter that is also public state belongs here; one that
is consumed and never exposed belongs under `Parameters`.

### Returns / Yields

What the value represents, plus any boundary a caller could get wrong:
`None` cases, empty collections, sentinels, ordering. `Yields` for
generators and async generators.

~~~
Returns
-------
`User` | `None`
    The matching user, or `None` if not found.
~~~

~~~
Yields
------
`User`
    Each matching user, in ascending ID order. Yields nothing if no
    users match.
~~~

### Raises

Only exceptions that are part of the public contract: validation
failures, violated preconditions, lookup errors a caller is expected to
handle. Give the condition for each. Skip exceptions that merely
propagate from dependencies, and conditions that cannot occur unless
something else is already a bug.

~~~
Raises
------
`ValueError`
    If the supplied language is not supported.
`LookupError`
    If no matching record exists.
~~~

### Warns

Only warnings a caller can act on, each with its condition, in the
`Raises` format.

### Notes

One plain line per limitation, the pointers to reference documents, and
the one-line pointer to a sibling symbol that owns an explanation. This
is where **Repeating an explanation** sends the reader. No advice, no
upgrade paths, no "if this ever bites".

~~~
Notes
-----
Held in memory, so a restart forgets what it answered.
``docs/usage.md`` records what a page costs.
~~~

### Examples

Runnable calls only, and only where prose cannot show the shape. No
narration between the lines. Use doctest form, so the example can run
as a test:

~~~
Examples
--------
>>> parse_duration("1h30m")
5400.0
~~~

When the call cannot run as a doctest (it needs an event loop, the
network, or credentials), use a code block instead:

~~~
Examples
--------
.. code-block:: python

    async for user in client.iter_users(active=True):
        ...
~~~

## Deletion

Apply the Generated descriptions rule first. Delete any remaining line that fails one of these.

| Test | Fails when |
|---|---|
| **Can a reader act on it?** | Knowing it changes nothing they would do. Rationale, step lists and implementation tours fail here. |
| **Is it still true next year?** | It describes what the code used to be, what it was compared against, what was rejected, or a figure read off a live third-party system. |
| **Is this the narrowest scope that holds it?** | It constrains one statement or one method and sits on the class instead. |
| **Is it written anywhere else?** | The signature, the annotations, a sibling docstring, or a reference document already says it. |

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

Then re-read once and delete any sentence a behavior-preserving refactor
would not change.

## Placement

Where a fact goes when the docstring is the wrong home.

| Fact | Goes |
|---|---|
| Why two adjacent statements are in this order, why a comparison is `>=`, why a field is set before `super().__init__`, why this number | A `#` comment at that line |
| How a subsystem fits together; a write order spanning classes; a flow across modules | The package `README.md`, or the reference documents |
| A third party's behavior, a measured figure, a rate or a limit | The matching reference document. Point at it from `Notes` |
| A convention holding across several classes | The package `README.md` or the repository's instructions file |
| A known limitation of this symbol | `Notes`, one plain line, no advice |
| Work still to do | A `TODO:` comment at the line, or an issue |
| What the code used to be, what was rejected, why a design won | Nowhere |

A comment that points at a docstring for the real explanation means the
explanation is at the wrong scope: move it to the comment and delete the
prose. And nothing at all for what the next line does, a restatement of
a name, or a header over a single statement.

**Before deleting a sentence, find out whether its content exists
anywhere else.** If it does not and it is a fact rather than an opinion,
move it. Do not drop it.

## Mechanics

- **Quotes.** A docstring that fits on one line keeps both `"""` on that
  line. Anything longer puts the summary on the opening line, indents
  the body, and closes with `"""` alone on its own line. Never open with
  a blank line.
- **Summary mood.** Imperative for a function, method or property:
  `"""Return a single card by ID."""`, `"""Return the remaining quota,
  in requests."""`. A declarative noun phrase for a module, class,
  constant, attribute or alias: `"""One day of the billing period."""`.
  Never `"""This function returns..."""`.
- **Wrapping.** Wrap a docstring or a standalone comment at **79**
  columns counting indentation. This is a hard limit, not a target:
  it is `[tool.ruff.lint.pycodestyle] max-doc-length` in
  `pyproject.toml`, `W505` is selected, and `ruff check src tests
  examples` enforces it in CI. Ruff's own carve-outs apply and nothing
  else does: a line that is one unbroken word, a line that fits once a
  trailing pragma is dropped, and a line ending in a URL that starts
  before the limit. A **trailing** comment is exempt: it sits on a code
  line, so its width answers to `line-length` and to `references/layout.md`.
- **Types.** The type in `Parameters`, `Attributes` and `Returns`
  matches the annotation exactly, type aliases included. Backtick every
  type, builtins included: `` `int` ``, `` `CardID` ``,
  `` `list[Card]` ``. Unions use `|` (`` `Card` | `None` ``), never
  `Optional` or `Union`.
- **Defaults.** No `, optional` suffix. The signature shows the default
  value, so mention a default only to say what it means: "`None` waits
  indefinitely."
- **Underlines.** Exactly the length of the header. `Parameters` gets
  ten dashes, `Returns` seven, `Raises` six, `Notes` five.
- **Dashes.** ASCII `--` only, and prefer a comma or a full stop.
- **Literals.** A code literal that is not a symbol (a header name, a
  path, a query parameter) takes double backticks: ``` ``Retry-After`` ```.
  A symbol in scope takes single: `` `BACKOFF_CEILING` ``.
- **Async.** Do not mention it; the signature shows it, and `Returns`
  describes the awaited value, never a coroutine. Mention it only where
  it changes what a caller must do: call ordering, concurrency limits,
  session lifetime.
- **Renderer.** Single backticks render as cross-references under Sphinx
  only when `default_role` is set; mkdocstrings renders them as code.
  Keep this style either way, and report a renderer that does not match
  it rather than changing the docstrings.

A type alias takes a summary line and nothing else, directly beneath the
statement, as a noun phrase:

```py
type PrintOdds = dict[PrintID, float]
"""Final odds per print, summing to 1.0."""
```

Say what a mapping's key and value mean when the types do not, and state
units or invariants the type system cannot. If an alias needs more than
one line, it probably wants to be a class.

## Section banners

A comment labelling a run of related declarations, in a module or a
class body. This reference owns its form, as it owns every
comment's.

```python
# ── Parsing ──────────────────────────────────────────────────────────────────
```

| Part   | Rule
|--------|-----
| Opener | `# ` then exactly two `─` (U+2500 BOX DRAWINGS LIGHT HORIZONTAL), then one space.
| Name   | Title Case. A literal command name keeps its own casing: `pip install`.
| Filler | One space after the name, then `─` repeated to the column limit **Wrapping** states.
| Width  | Exactly that limit, indentation included, so banners at different indents end on the same column.
| Before | Two blank lines at module level, one inside a class body.
| After  | Exactly one blank line.

The filler is box drawing, not punctuation, so the rule against dashes
in prose does not reach it. Never substitute an em dash, a hyphen or
`=`. A banner is a standalone comment, so `W505` governs it: it stops
one column short of `references/layout.md`'s code target rather than landing
on it, marking the comment edge exactly and the code target
approximately. One banner for one declaration is noise, which no script
can see -- it stays on the checklist.

## Revising

Compare the docstring against the current implementation first. Read
`references/docs/examples.md` before the first revision in a session.

- **Keep what is accurate**, even in a style you would not have chosen.
  When the code changed, touch only the lines that change with it. When
  the task is an audit, bring the whole docstring into line.
- **Fix what contradicts the code.** The implementation is the source of
  truth, unless the task is to change the behavior. A docstring naming a
  field or a method that no longer exists is the first thing to find.
- **Add** an undocumented exception, an unstated `None` case, an
  empty-collection guarantee, a missing unit.
- **Cut** restated signatures, implementation steps, speculation, and
  references to renamed or deleted objects.
- **Cut every heading not in Sections.** Keep anything under it that is
  a live constraint, as one sentence or as a comment at the line it
  governs, and delete the rest. Report what you cut.
- **Convert other styles.** A Google or reST docstring is rewritten into
  this layout; `references/docs/special-cases.md` gives the mapping.

## Validation

- [ ] Every claim is verified in the code; nothing is invented, and
      nothing names a symbol that does not exist.
- [ ] Summary is one sentence, capitalized, in the right mood for the
      kind of symbol, ending in a period, on the opening line.
- [ ] Every heading is from **Sections**, in order; none was invented;
      none is empty.
- [ ] No section, sentence or entry a caller could do without.
- [ ] Nothing restates the name, signature or annotations.
- [ ] Boundary cases stated: `None` conditions, empty collections,
      sentinels, ordering.
- [ ] Units given for every number.
- [ ] `Raises` lists only exceptions a caller can act on, each with its
      condition.
- [ ] No history, no rejected approach, no design argument, no
      walkthrough, no measurement date, no bold.
- [ ] Every fact is at the narrowest scope that holds it, and appears
      once; every external fact points at one reference.
- [ ] Types backticked and matching the annotation, unions written with
      `|`, underlines length-matched, ASCII dashes, prose wrapped at the
      limit **Wrapping** states.
- [ ] Every section banner labels a group of declarations rather than
      one, and its name is Title Case unless it is a literal command
      name.
- [ ] Only `TODO`, `FIXME`, `NOTE` as markers.
- [ ] It survives a behavior-preserving refactor unchanged.

When a shell is available, `python -I scripts/lint_docs.py <file>`
checks the mechanical items on this list. It reads its column limit
from `pyproject.toml` through `ruff_limits.py` in the `references/layout.md`
skill, which also supplies ruff's carve-outs, so this checker and
`check_style.py` never disagree about one line.