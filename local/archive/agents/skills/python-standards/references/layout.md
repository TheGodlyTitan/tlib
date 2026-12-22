# Python Layout

Every rule here is about shape, never meaning. If a rule would change
what the code does, the rule loses.

**Surface:** the shape of every code line in `src/`, `tests/` and
`examples/`. Line width, horizontal alignment, punctuation of
multi-line constructs, quote characters, and whether a value is bound
to a local before it is passed.

Two things nothing owns, and neither is a gap to fill: what any string
says -- this reference decides how a string is built and quoted, never
its wording -- and vertical structure, meaning file order, class order,
and where a blank line separates two statements.

## Workflow

1. Read the module you are about to change and copy its existing
   alignment columns rather than inventing new ones.
2. Write the change, applying **Column Limit** and **Alignment** as you
   type. Both are cheaper to get right than to retrofit.
3. Apply the remaining sections to every construct you touched.
4. Run `scripts/check_style.py` over the files you changed, fix every
   error, judge every warning, then walk the checklist.

## Precedence

Under the skill-wide ladder, layout resolves its own conflicts in this
order:

1. **Correct at runtime.** A trailing comma that creates a tuple, a
   broken string, a line split that changes behaviour: layout never
   wins against this.
2. **The hard limit.** `[tool.ruff] line-length` in `pyproject.toml`,
   enforced by `ruff check src tests examples` in CI. Nothing below
   beats it.
3. **Alignment.** An alignment column beats the target.
4. **The target.** See **Column Limit**.

Where a rule here is silent, match the surrounding module -- but only
for alignment columns and the positional-argument carve-out.

## Column Limit

Two tiers, and only one of them can fail a build.

| Tier | Where it is set | Applies to | Severity |
|---|---|---|---|
| **Hard limit** | `[tool.ruff] line-length` in `pyproject.toml` | Every code line, a trailing comment included | Error |
| **Target** | **80**, stated here and nowhere else | Lines you write or touch | Advisory |

The target is one column past the doc limit that `references/docs.md`
states, which is what makes a section header a ruler: a header marks
the comment edge exactly, and the code target approximately - one
column wide of it.

Count characters, not bytes. A header's box-drawing characters are
three bytes each, so byte counting reports a header as far longer than
it is.

**Between the target and the hard limit, leave the line.** Keeping an
alignment column is worth the extra columns, and no file is edited to
meet the target alone.

Past the hard limit, in this order:

1. Shorten a name, or bind a subexpression to a local.
2. Break the construct onto one item per line.
3. Split the string into implicitly concatenated parts.

Never reach the limit by deleting the alignment of a neighbouring line.
Never reach it with a backslash continuation; parentheses already do
the job.

The limit a comment or docstring line answers to is not this one.
`references/docs.md` owns those lines and states their limit, and
`scripts/check_style.py` does not measure them. A **trailing** comment
sits on a code line and answers to the hard limit above.

## Alignment

Related lines read as a table. The alignment column is the longest key
plus one space, so the shortest key carries the most padding and the
longest carries exactly one.

**One keyword argument per line is spaced and aligned.**

```python
handler = logging.FileHandler(
    filename = path,
    mode     = "a",
    encoding = "utf-8",
)
```

**A parameter list aligns on its annotations.**

```python
def __init__(
    self,
    path:    Path,
    timeout: float,
) -> None:
```

**A run of assignments aligns on the `=`.** A run is two or more
consecutive assignment statements at the same indentation with nothing
between them.

```python
self.path    = path
self.timeout = timeout
self.retries = retries
```

These three spellings are what `pyproject.toml` pins `E221`, `E251` and
`E272` into `ignore` for. The comment there says which rule each code
would otherwise strip.

### What Is Not Aligned

- **Several arguments packed on one line.** There is no column to align
  to, so write PEP 8 spacing: `timedelta(hours=1, minutes=30)`. Pack
  only when the arguments are a single short group, such as the fixture
  values of one object.
- **A run broken by anything.** A comment, a blank line, or a statement
  that is not an assignment ends the run. The next run computes its own
  column.
- **An annotated assignment.** A run aligns on `=` only where no
  annotation sits in front of it; where one does, the annotation is the
  column.
- **A call that leads with a positional argument,** such as
  `open(path, encoding="utf-8")` or `sorted(items, key=len,
  reverse=True)`. Its keyword arguments are option flags rather than a
  table, and code is often written both ways. Match the module you are
  in and leave the choice alone.

### When A Column Breaks

Adding one long key widens the whole block. Resolve it in this order:

1. **Leave the line and keep the column,** as long as it stays inside
   the hard limit. This is usually the answer.
2. Shorten the new name.
3. Extract the long value to a local above the call.

Two aligned blocks inside one call, or one abandoned alignment, are
both worse than any of the three.

## Trailing Commas

**Every multi-line bracketed construct ends its last item with a
comma:** call arguments, parameter lists, and list, tuple, set and dict
literals.

The comma is what makes the next line a one line diff instead of a two
line one, and it is why a one element tuple is a tuple at all.

Three exclusions:

- **The import block and `__all__.`** `references/imports.md` requires the
  same comma there; it states the rule and owns the form.
- **A construct written on one line** takes no trailing comma, with the
  one element tuple as the standing exception.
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
summary = (
    "Backup complete\n"
    f"Copied {count} files from {source}\n"
    f"Written to {target}"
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
LOG.info("Loaded %s records from %s", count, path)
```

That exception needs no carve-out in the checker: a logging call holds
a template and no `%` operation, so there is nothing to exempt. A `%`
or `.format` inside a logging call is a finding like any other.

## Whitespace

- **No trailing whitespace on any line,** blank lines included. It is
  invisible in review and shows up in every diff that touches the line.
- **Spaces only, four per level.** No tabs.
- **One space on each side of a binary operator and of an aligned `=`.**
  No space inside a bracket, and none before a comma or a colon.

The bracket and comma half of that last rule is ruff's `E201`-`E211`,
which are preview-only today and therefore unenforced. `check_style.py`
reports it as a **warning** so the standard is visible without
duplicating a rule ruff may stabilise later. If ruff stabilises them,
delete the check rather than keeping two verdicts on one line.

## Variable Extraction

**An attribute chain two levels deep or more is bound to a named local
before it is passed as an argument.** The local names the value, which
is what the reader of the call actually needs.

```python
# Correct
directory = self.path.parent
entries   = sorted(os.listdir(directory))

# Avoid
entries = sorted(os.listdir(self.path.parent))
```

This is about arguments. A chain is fine as the receiver of a call
(`await self._queue.join()`), as the target of an assignment, and
anywhere it is the whole expression.

One local per value, named for the value and not for its path. Extract
only what is passed; a local used once immediately below is the point
of the rule, not a smell.

## Properties

`references/naming.md` owns member kind: whether an accessor is a
property at all, and what it is called. Nothing about that rule is
restated here. `check_style.py` carries a **warning** for the
detectable half of it -- a property that awaits, raises, or reaches for
the filesystem or the network -- because the checker lives here, not
because the rule does.

A property's **name** is a noun or a predicate
(`references/naming.md`); its **docstring** is still imperative
(`references/docs.md`). Those govern different things and do not need
reconciling.

A comment never argues for a layout choice - `references/docs.md` bans
it, and this reference is the place the argument already lives.

## Scripts

Run with the project's Python interpreter; paths are relative to this
skill's directory.

```bash
python scripts/check_style.py
python scripts/check_style.py --strict src/scrydex/core
python scripts/check_style.py --format json src tests
python scripts/test_check_style.py
```

With no paths it checks `src`, `tests` and `examples` - the same three
`ruff check` is given in CI. It reads the files and writes nothing.
Exit 0 means clean or warnings only, 1 means an error (or any finding
with `--strict`), and 2 means a path does not exist, a file does not
parse, or `pyproject.toml` declares no limits.

| Option           | Effect
|------------------|-------
| `--strict`       | Exit 1 when anything was reported, warnings included.
| `--limit N`      | Override the hard limit. Defaults to `pyproject.toml`'s `line-length`.
| `--target N`     | Override the target. Defaults to one past the doc limit.
| `--format`       | `text` or `json`. JSON carries the severity and the limits used.
| `--align-all`    | Also check a call that leads with a positional argument, which **What Is Not Aligned** leaves to the module.
| `--align-exempt` | Comma separated call names to skip for alignment. Empty by default.

- `scripts/check_style.py` is the checker. Errors are the rules a build
  can fail on; warnings (`wide-line`, `bracket-space`, `chain-arg`,
  `property-io`) need judgment, not a blind fix.
- `scripts/ruff_limits.py` reads both column limits out of
  `pyproject.toml` and reproduces ruff's pragma, URL and single-chunk
  carve-outs. `references/docs.md`'s `lint_docs.py` imports the same
  module, so neither checker can disagree with ruff or with the other.
  It is not run directly.
- `scripts/test_check_style.py` is the self-check: it asserts each rule
  fires on a fixture that breaks it and stays quiet on one that does
  not. Run it after editing a check.

Record a deliberate exception on the line itself:

```python
matrix = build(a, b)  # style: ignore[bracket-space] -- generated table
```

Suppressions are rare, and each one carries a reason.

Two things no script can see: a missing comma that collapsed a one
element tuple into a plain value, because no item list is left to
inspect; and anything on the checklist below.

## Validation

Judgment items only; the script covers the rest.

- [ ] No line passed the hard limit to preserve an alignment column,
      and no alignment was abandoned to get under the target.
- [ ] Arguments packed onto one line are a single short group, not a
      block that should be one per line.
- [ ] Each attribute chain passed as an argument is bound to a local
      named for the value, not for its path.
- [ ] Strings are built by implicit concatenation, and the only `%`
      template is in a logging call.
- [ ] Every `property-io` warning was judged, not silenced.
- [ ] Leftovers converted are inside the change, and no unrelated file
      was reformatted.
