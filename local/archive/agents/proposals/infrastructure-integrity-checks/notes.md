# Notes — infrastructure integrity checks

## Source ideas

- `agent-rules.md` §Implementation Ideas → "Validate references between skills
  and rules."
- `skills-vs-rules.md` §Open Questions → "How should rules, skills and scripts
  be tested for consistency?"
- `skill-update.md` → the `agent-skills` meta-skill should cover "Reviewing
  skills" and "Testing skills". It covers both as *instructions*; only
  structure is covered by *code*.
- Prior retrospective R-04 ("Checker blind spots") and I-01 — both say the
  checker is the thing that finds what prose review misses.

## Evidence gathered

The checker exists and works, and nothing runs it:

```
$ for d in .claude/skills/*/; do python check_skill.py "$d" --strict; done
agent-orchestration   [OK]
agent-retrospective   [FAIL] SKILL.md references missing file:
                             'references/retrospective-template.md'
agent-skills          [OK]
code-simplification   [WARN] Non-standard top-level directory 'examples/'
python-standards      [WARN] Script 'scripts/astcheck.py' is missing a '#!' shebang
                      [WARN] ... pkgindex.py, ranges.py, rep.py
```

That `[FAIL]` was committed. The prior retrospective (2026-12-19) recorded
I-01 (shebangs) and I-02 (`examples/`) as pending; both are still pending, and
the retrospective itself shipped a new `[FAIL]` in the skill it was rewriting.

Dead references the checker **cannot** see, found by hand during the audit:

| Reference | In | Target status |
|---|---|---|
| `.agents/skills/dev-workflow/scripts/check_proposal.py` | `verify-scope.ps1`, `progress.md` | deleted `220c6b0` |
| `.agents/skills/python-layout/SKILL.md:68-80` | `code-standardization/proposal.md` | deleted `220c6b0` |
| `.agents/skills/import-organizing/SKILL.md:158-167` | same | deleted `220c6b0` |
| `docs/reference/testing.md` | `.github/workflows/ci.yml` header | actual `docs/testing.md` |
| `.local/branches/<branch>/` | retired `dev-workflow/SKILL.md` | actual `.local/claude/branches/` |
| `docstring-writing` skill | retired `dev-workflow/SKILL.md` | deleted `220c6b0` |

`check_skill.py` validates references *within* a skill directory. Every entry
above crosses a boundary it does not look across.

## Scope boundary with other proposals

- `standards-enforcement-automation` checks `src/` and `tests/`. **This**
  proposal checks `.claude/` itself. They share only the CI workflow file.
- `skill-inventory-cleanup` removes `code-simplification`, clearing one WARN.
  This proposal does not depend on that; it only reports.

## What NOT to build

- A general link checker for the whole repository. `docs/` has 14 files and its
  own conventions; `lint_docs.py` already validates file references *from
  Python comments*. Scope this to `.claude/` plus the branch records that
  reference it.
- Semantic validation ("does this skill contradict that one?"). Not
  deterministic. Stays an Agent step in `agent-skills` §4.
