# Auditing a whole codebase

For a pass over many modules. The scripts live in the skill's
`scripts/` folder; run them with `python -I` from anywhere and pass
paths as arguments.

## Procedure

1. **Establish a baseline you can diff against.** Copy the tree, record
   the test result, record the linter's current findings. Code must not
   change; a before-and-after AST comparison with docstrings stripped is
   one check. For Pydantic models, capture both schema modes before
   editing. Follow **Generated descriptions** below. Check each
   proposed removal against external and agent-facing contracts.

   ~~~bash
   cp -r src /tmp/baseline-src
   python -I scripts/lint_docs.py src > /tmp/lint-before.txt
   ~~~

2. **Read the reference documents first.** You cannot apply "state a
   third party's behavior once, with a link" without knowing which
   facts already have a home. Check that every path a docstring links to
   exists (`lint_docs.py` reports the ones that do not).
3. **Work module by module.** For each, list the rules it breaks, then
   rewrite. Verify before moving on: AST unchanged, tests unchanged,
   lint no worse, no docstring or standalone comment line over the
   limit `SKILL.md`'s **Wrapping** states. Compare schemas and run the
   relevant behavior tests before accepting an edit.

   ~~~bash
   python -I scripts/astcheck.py /tmp/baseline-src src path/to/module.py
   python -I scripts/lint_docs.py src/path/to/module.py --root .
   ~~~

4. **Patch by exact text or exact line range, never by free-hand
   rewrite.** For a handful of docstrings in a file, use the editor's
   string-replace tool: it matches text, so a line number cannot drift.
   For many blocks in one file, list them with `ranges.py`, write one
   spec, and apply it with `rep.py` in a single pass.

   ~~~bash
   python -I scripts/ranges.py src/pkg/models.py --text
   python -I scripts/rep.py src/pkg/models.py --dry-run < spec.txt
   python -I scripts/rep.py src/pkg/models.py < spec.txt
   ~~~

   Take line numbers from a fresh `ranges.py` run on the file you are
   about to change, never from a concatenated listing, and never from
   memory after an earlier edit. All numbers in one spec refer to the
   file before the spec applies, so run `ranges.py` again before the
   next spec. An `INLINE` range holds code as well as the comment or
   docstring: rewrite the whole line, code included, and pass
   `--allow-inline`. The AST check catches anything that slips.
5. **Batch the repetitive tail.** Dozens of near-identical enums or
   models are a table of `(file, symbol, text)` driven by one script
   that writes a `rep.py` spec per file, not dozens of hand edits. To
   add a class docstring, use `@@i <line>` with the line that ends the
   class header, not the line before the first statement: a leading
   comment lives between the two.
6. **Run the per-module checks the task names**, and say plainly which
   you could not run and why.
7. **Finish with a whole-tree check.**

   ~~~bash
   python -I scripts/astcheck.py /tmp/baseline-src src
   python -I scripts/lint_docs.py src --root .
   ~~~

## What the scripts check

`astcheck.py BASE NEW [FILE ...]` parses every `.py` file in both trees,
removes docstrings and every other bare string-literal statement, and
compares the results. It reports `AST DIFF`, `NEW FILE`, `DELETED`,
`MISSING` and `SYNTAX` lines and exits 1 on any of them. Comments are
not in the AST, so comment edits never show up as a difference.

`ranges.py FILE [--text]` prints one `@@ <start> <end>   # <KIND>
<owner>` header per docstring or comment block, in a form `rep.py`
accepts as-is. KIND is `DOC` (module, class or function docstring),
`ATTR` (any other bare string), `CMT` (a run of full-line comments at
one indentation) or `INLINE` (shares its line with code). `--text`
prints each block's lines under its header.

`rep.py FILE [--dry-run] [--allow-inline] < SPEC` applies a spec of
`@@ <start> <end>` replacements and `@@i <line>` insertions (insert
after `<line>`; `0` is the top). A block with no lines deletes its
range. Trailing blank lines in a block are dropped; a line holding
only `\` is a blank line that is kept, and `\@@` is a literal `@@`.
It refuses, and writes nothing, on overlapping ranges, an insertion
inside a replaced range, an out-of-bounds line, an empty spec, or an
`INLINE` header without `--allow-inline`. Line endings and the final
newline are preserved.

`lint_docs.py PATH [PATH ...] [--root DIR]` scans only docstrings and
comments. Errors (exit 1):

- a docstring or standalone comment line over the limit `SKILL.md`'s
  **Wrapping** states (a trailing comment is a code line, and exempt)
- a section banner whose form or width is wrong
- an em or en dash
- bold (`**text**`)
- a marker other than `TODO`, `FIXME`, `NOTE`
- a ``docs/...`` or other file path that does not exist under `--root`

Review items, printed but not failing: wording that usually signals
emphasis, history or measurement ("deliberately", "load-bearing",
"measured", "no longer", "used to", "on purpose", "the point").
Read each one; some are fine in context.

## Generated descriptions

A docstring can be part of a generated schema or tool contract. This
rule takes precedence over Model fields, Deletion and Revising. Check
what downstream readers actually receive. Remove only genuinely
redundant wording. Preserve meaning, business context, constraints,
agent instructions and information used by external systems or tool
calling interfaces, even if it repeats information in the source.
When unsure, keep it. Record exceptions by symbol, consumer and reason.

For Scrydex Pydantic changes use the same interpreter and dependencies in
both runs. Run the self-check with `python -I scripts/test_check_schemas.py`. From the skill directory run the following with absolute
paths to the original and edited source roots and evidence files.

```
python -I scripts/check_schemas.py capture BEFORE_SRC before.json
python -I scripts/check_schemas.py capture AFTER_SRC after.json
python -I scripts/check_schemas.py compare before.json after.json
```

Review each difference against the consumer contract. Record only
explicitly approved paths and exact old and new descriptions in a
separate JSON array of `path`, `before` and `after` records. Use the exact
path array printed by the checker. Recheck with `compare before.json after.json
--approve approvals.json`. Never derive approvals automatically from
observed changes. Keep the snapshots and approval file for review.
Require unchanged validation, serialization and all other schema
properties. Verify runtime behavior separately with relevant tests.
