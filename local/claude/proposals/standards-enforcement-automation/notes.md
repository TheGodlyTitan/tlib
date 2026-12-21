# Notes — standards enforcement automation

## Source ideas

- `skills-vs-rules.md` §Deterministic Enforcement → "Rules communicate
  standards, but do not guarantee compliance. … Prefer deterministic
  enforcement over probabilistic compliance." / "Hooks should trigger them
  automatically where appropriate."
- `agent-rules.md` §Deterministic Enforcement → "Use hooks and CI to
  automatically enforce machine-verifiable standards."
- `branch-workflow.md` §Implementation Ideas → "Define verification gates for
  each implementation phase."
- `session-retrospection.md` §Rules and standards → "Could an existing rule be
  replaced with automated enforcement?"
- `agent-skills/SKILL.md` §4 → "Deterministic logic in scripts. Regex checks,
  scaffolding and validation are executable, not prose."

Every one of these says the same thing. The checkers already exist. Nothing
runs them.

## Evidence gathered

Five checkers, measured from the repository root on 2026-12-19:

```
check_style.py src tests      → 299 files, 0 errors, 105 warnings (wide-line)
check_naming.py src/scrydex   → 231 modules, 0 errors, 0 warnings
lint_docs.py src              → 231 files, 0 errors, 5 review items
check_imports.py src ...      → 1 finding (documented migration IMP003 exception)
check_schemas.py              → (used only during docstring edits)
```

CI runs none of them:

```yaml
- name: Lint        → ruff check src tests examples
- name: Type-check  → mypy
- name: Test        → pytest tests/unit -q --cov --cov-fail-under=97
```

## The CWD defect — reproduced

`SKILL.md` §Scripts: *"Run them from this skill's directory with the project's
interpreter; paths below are relative to it."* with the example
`python -I scripts/lint_docs.py src`.

```
$ cd .claude/skills/python-standards && python -I scripts/lint_docs.py ../../../src
ERROR  ..\..\..\src\scrydex\__init__.py:10: missing file docs/architecture.md
ERROR  ..\..\..\src\scrydex\account\namespace.py:50: missing file docs/usage.md
... 40 more ...
231 files, 42 errors, 5 review items
```

```
$ cd <repo root> && python -I .claude/skills/python-standards/scripts/lint_docs.py src
231 files, 0 errors, 5 review items
```

Cause, `lint_docs.py:198`:

```python
parser.add_argument("--root", default=".", type=pathlib.Path,
                    help="directory that file references resolve against")
```

`--root` defaults to the CWD and is **not mentioned anywhere in `SKILL.md`**.
Following the skill literally produces 42 fabricated errors.

This matters more than it looks: an agent that sees 42 errors it did not cause
will either try to "fix" them (editing docstrings that are correct) or
rationalize them away (learning to distrust the checker).

## Baseline for the measurable claim

`code-standardization/proposal.md` §1, at `6b44ed3` on 2026-12-17:

> the 299 Python files across 35 areas produced **2,829 layout errors and 169
> warnings**. The docs checker found **23 errors and 66 review items**.

Current: 0 / 105 and 0 / 5. The branch did the work by hand, phase by phase,
over 38 planned phases. Nothing prevents the next 2,829 from accumulating the
same way.

## Hook scoping

The hook must not run the checkers over the whole tree on every edit — 299
files, five checkers. It must run only on the file just written. `check_style.py`
and `lint_docs.py` both accept file paths; `check_naming.py` and
`check_imports.py` operate on packages and are therefore **CI-only**.

| Checker | Per-file? | Hook | CI |
|---|---|---|---|
| `check_style.py` | yes | ✅ | ✅ |
| `lint_docs.py` | yes | ✅ | ✅ |
| `check_naming.py` | package-scoped | ❌ | ✅ |
| `check_imports.py` | package geometry | ❌ | ✅ |
| `check_schemas.py` | needs a before/after pair | ❌ | ❌ (branch gate) |

## The 105 warnings

All `wide-line` (82–88 columns, under the 88 limit, over the 80 target). Both
`check_style.py` and `check_naming.py` exit 0 on warnings alone and take
`--strict` to fail. CI must **not** use `--strict`, or it fails on day one for
a target that is advisory by design.
