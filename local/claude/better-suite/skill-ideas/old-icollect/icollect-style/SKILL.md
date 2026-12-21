---
name: icollect-style
description: >
  Visual layout standard for iCollect Python: the 80 column limit,
  column alignment of keyword arguments and assignment runs, trailing
  commas, quote and string construction style, section header comments,
  property versus method, private naming, and binding an attribute
  chain to a local. Use whenever Python is written, edited, or reviewed
  in this repo, and when asked to "clean up", "align", "reformat", or
  "fix the style of" a module.
---

# iCollect Style

No formatter and no linter config exist in this repo, so layout is held
by hand. These rules are the enforcement.

Every rule here is about shape, never meaning. If a rule would change
what the code does, the rule loses.

## Scope

**Surface:** the visual layout of every `.py` file in the package and
the test suite. Line width, horizontal alignment, punctuation of
multi-line constructs, quote characters, comment headers, member
naming, and whether a value is reached through a property or a call.

**Owns:** where characters sit on the line, and which of two equivalent
spellings is written.

**Does not own:**

- The import block: its grouping, its ordering, the alignment inside
  it, and its trailing commas.
- The text inside a docstring: its wrap width, its sections, and its
  quote placement.
- The alignment of a `type` alias group, and which type any annotation
  states.
- The wording of any comment, log message, error message, or player
  facing string. This skill decides how a string is built and quoted,
  never what it says.
- Vertical structure beyond the blank lines around a section header:
  file order, class order, and where a blank line separates two
  statements.

## Workflow

1. Read the module you are about to change and copy its existing
   alignment columns rather than inventing new ones.
2. Write the change, applying **Column Limit** and **Alignment** as you
   type. Both are cheaper to get right than to retrofit.
3. Apply the remaining sections to every construct you touched.
4. Run the script over the files you changed, then the checklist.

Leftovers are everywhere, because these rules postdate most of the
tree. Convert what you are already editing. Never sweep a file you had
no other reason to open.

## Precedence

1. **Correct at runtime.** A trailing comma that creates a tuple, a
   broken string, a line split that changes behaviour: layout never
   wins against this.
2. **The 80 column limit.** It beats any alignment rule. See
   **Alignment** for what to do when a column no longer fits.
3. **These rules.**
4. **The surrounding module.** Where a rule is silent, match the file.

## Column Limit

**No line exceeds 80 characters,** counted in characters from the start
of the line, indentation included. A section header lands exactly on 80
and is the ruler every other line is measured against.

Count characters, not bytes. A header's box drawing characters are
three bytes each, so byte counting reports a header as far longer than
it is.

When a line does not fit, in this order:

1. Shorten a name, or bind a subexpression to a local.
2. Break the construct onto one item per line.
3. Split the string into implicitly concatenated parts.

Never reach the limit by deleting the alignment of a neighbouring line.
Never reach it with a backslash continuation; parentheses already do
the job.

## Alignment

Related lines read as a table. The alignment column is the longest key
plus one space, so the shortest key carries the most padding and the
longest carries exactly one.

**One keyword argument per line is spaced and aligned.**

```python
embed = ResultEmbed(
    title       = title,
    description = description,
    color       = Color.red(),
)
```

**A parameter list aligns on its annotations.**

```python
def __init__(
    self,
    bot:    BotClient,
    config: LoaderConfig,
) -> None:
```

**A run of assignments aligns on the `=`.** A run is two or more
consecutive assignment statements at the same indentation with nothing
between them.

```python
self.config = config
self.db     = database
self.cache  = cache
```

### What Is Not Aligned

- **Several arguments packed on one line.** There is no column to align
  to, so write PEP 8 spacing: `build(id="s_main", name="Main")`. Pack
  only when the arguments are a single short group, such as the fixture
  values of one object.
- **A run broken by anything.** A comment, a blank line, or a statement
  that is not an assignment ends the run. The next run computes its own
  column.
- **A call that leads with a positional argument,** such as
  `mapped_column(String, nullable=False)` or `relationship("Card",
  foreign_keys=[card_id])`. Its keyword arguments are option flags
  rather than a table, and the repo writes them both ways. Match the
  module you are in and leave the choice alone.

### When A Column Breaks

Adding one long key widens the whole block and can push a line past 80.
Resolve it by shortening the new name or by extracting the long value
to a local above the call. Two aligned blocks inside one call, or one
abandoned alignment, are both worse than either.

## Trailing Commas

**Every multi-line bracketed construct ends its last item with a
comma:** call arguments, parameter lists, list, tuple, set and dict
literals, and `__all__`.

```python
__all__ = (
    "StyleError",
)
```

The comma is what makes the next line a one line diff instead of a two
line one, and it is why a one element tuple is a tuple at all.

Two exclusions:

- **A construct written on one line** takes no trailing comma.
- **A comprehension** has no item list to close, so its final clause
  takes no comma.

An implicitly concatenated string block is not a collection, so its
parts carry no commas between them; see **Strings**. The block as a
whole is still one item, and takes the trailing comma of whatever list
it sits in.

## Strings

**Double quotes.** Single quotes appear only to avoid escaping a double
quote inside the string. Docstrings use triple double quotes.

**A multi-line string is built by implicit concatenation** inside
parentheses, one line per visual line of output.

```python
description = (
    "**Account Deleted**\n"
    f"> {icon} **{name}**'s account has been deleted.\n"
    f"> -# This cannot be undone."
)
```

A comma between two string literals silently produces a tuple, so there
are none. Neither is there `+`, a backslash continuation, nor `join`
over literals. `join` is for a sequence computed at runtime.

**Interpolate with an f-string.** Never `%` or `.format`, with one
exception: a logging call passes a `%s` template and its arguments
separately, because logging only formats the message if the record is
actually emitted.

```python
LOG.info("Loaded %s cards from %s", count, path)
```

## Section Headers

A section header is a comment that labels a run of related code inside
a module or a class body.

```python
# ── Identity ──────────────────────────────────────────────────────────────────
```

| Part   | Rule
|--------|-----
| Opener | `# ` then exactly two `─` (U+2500 BOX DRAWINGS LIGHT HORIZONTAL), then one space.
| Name   | Title Case. A literal command name keeps its own casing: `/catalog browse`.
| Filler | One space after the name, then `─` repeated until the line is exactly 80 characters.
| Width  | Exactly 80 characters including indentation, so headers at different indents end on the same column.
| Before | Two blank lines at module level, one inside a class body.
| After  | Exactly one blank line.

The filler is box drawing, not punctuation, so a rule against dashes in
prose does not reach it. Never substitute an em dash, a hyphen, or `=`.

A header labels a group. One header for one member is noise.

## Properties And Methods

**A no-parameter accessor that reads state the object already holds is
a property.** It is named as a noun (`label`, `total`) or as a
predicate (`is_empty`, `has_multiple_sets`).

```python
@property
def is_empty(self) -> bool:
    return not self.series_pool
```

**Everything else is a method,** and a method is named as a verb
(`describe`, `summarize`, `verify_root`). A no-parameter callable is a
method when any of these holds:

- It awaits.
- It touches the database, the filesystem, or the network.
- Raising is part of its contract, as in a `raise_for_*` guard.
- It mutates the object or anything the object owns.

A property that can raise or block is a trap: a reader sees an
attribute and expects an attribute.

## Private Members

**A single leading underscore marks everything that is not public,** on
methods, module level functions, attributes, and module level
constants. Public means named in `__all__`, or reachable by a caller
outside the module as part of its advertised interface.

```python
def _roll(weights: WeightMap) -> Rarity:
    ...
```

**Never use a double leading underscore for privacy.** Name mangling
buys nothing here and breaks subclassing and introspection. A leading
double underscore appears only on a dunder the language or a library
defines.

## Variable Extraction

**An attribute chain two levels deep or more is bound to a named local
before it is passed as an argument.** The local names the value, which
is what the reader of the call actually needs.

```python
# Correct
player_id = interaction.user.id
result    = await service.get_player(player_id)

# Avoid
result = await service.get_player(interaction.user.id)
```

This is about arguments. A chain is fine as the receiver of a call
(`await self._bot.wait_until_ready()`), as the target of an assignment,
and anywhere it is the whole expression.

One local per value, named for the value and not for its path. Extract
only what is passed; a local used once immediately below is the point
of the rule, not a smell.

## Whitespace

- **No trailing whitespace on any line,** blank lines included. It is
  invisible in review and shows up in every diff that touches the line.
- **Spaces only, four per level.** No tabs.
- **One space on each side of a binary operator and of an aligned `=`.**
  No space inside a bracket, and none before a comma or a colon.

## Scripts

`scripts/check_style.py` checks the mechanical rules across the paths
it is given, and reports nothing that needs judgment.

```bash
./.venv/Scripts/python.exe .claude/skills/icollect-style/scripts/check_style.py
./.venv/Scripts/python.exe .claude/skills/icollect-style/scripts/check_style.py --strict
./.venv/Scripts/python.exe .claude/skills/icollect-style/scripts/check_style.py icollect/api/content
```

With no paths it checks `icollect` and `tests`. It reads the files and
writes nothing. It warns and exits 0 by default, exits 1 with
`--strict` if anything was reported, and exits 2 if a path does not
exist or a file does not parse.

| Option           | Effect
|------------------|-------
| `--strict`       | Exit 1 when anything was reported. Off by default.
| `--limit N`      | Override the column limit. Defaults to 80.
| `--align-all`    | Also check a call that leads with a positional argument, which **What Is Not Aligned** leaves to the module.
| `--align-exempt` | Comma separated call names to skip for alignment. Empty by default.

It covers the column limit, whitespace, section header form and
spacing, trailing commas, quote choice, keyword alignment, and name
mangling. Two things it cannot see: a missing comma that collapsed a
one element tuple into a plain value, because no item list is left to
inspect; and anything needing judgment. Property versus method,
variable extraction, and whether a header labels a real group stay on
the checklist.

## Validation

Judgment items only; the script covers the rest.

- [ ] No line went over 80 to preserve an alignment column, and no
      alignment was abandoned to get under 80.
- [ ] Arguments packed onto one line are a single short group, not a
      block that should be one per line.
- [ ] Every new `@property` reads held state, cannot raise, and cannot
      block; every verb-named member is a method.
- [ ] Each attribute chain passed as an argument is bound to a local
      named for the value.
- [ ] Every section header labels a group of members rather than one.
- [ ] A header's name is Title Case unless it is a literal command
      name.
- [ ] Strings are built by implicit concatenation, and the only `%`
      template is in a logging call.
- [ ] Leftovers converted are inside the change, and no unrelated file
      was reformatted.
