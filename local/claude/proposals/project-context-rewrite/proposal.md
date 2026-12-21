# Project Context Rewrite

## 1. Overview

**Replace** `.claude/CLAUDE.md`. Remove the 56 lines that are a verbatim copy
of an installed plugin skill. Keep the ~24 lines of owner-original policy.
Add the six project facts a new session currently has to discover for itself —
the verification commands, the credit-spend hazard, the branch record location,
the 1.7 GB database, the skill routing, and the no-formatter rule.

**Problem solved.** The only always-loaded file in the repository spends half
its budget restating a skill that is already installed and already in the
system prompt, and omits every fact that is actually specific to this project.

**Why necessary.** `CLAUDE.md` is enforcement layer −1: it is loaded before any
decision, in every session, for every task. It is the most expensive context in
the repository per line and currently the least project-specific. The same
duplication finding that condemns `code-simplification` applies here, with the
aggravating factor that this file cannot be routed around.

## 2. Current state

104 lines (74 non-blank). Structure: a title (`# AGENTS.md`), a three-line project description,
a nine-line directory map, and a 70-line "Guidelines" section in six numbered
parts.

**Sections 1–4 are a copy of `andrej-karpathy-skills:karpathy-guidelines`.**

```
$ diff <(tail -n +20 .claude/CLAUDE.md) <(tail -n +8 <plugin>/karpathy-guidelines/SKILL.md)
```

differs only in heading depth (`###` vs `##`), the section header wording, and
one dropped clause ("Push back when warranted"). Sections 5–6 are present only
in `CLAUDE.md`. Full diff output in `notes.md`.

The plugin is installed, listed in this session's available skills, and
`ponytail` — active in every response — covers §2 "Simplicity First" more
forcefully than the copy does.

**Sections 5 and 6 are owner-original and valuable.** §5 ("Pushback Is
Welcome") states an explicit owner preference about disagreement and an
approval boundary for irreversible actions. §6 states a skill-discipline
policy. Both meet admission criteria in
`references/knowledge-separation.md`; neither is duplicated anywhere.

**Defects in the remaining content:**

- Titled `# AGENTS.md`, named `CLAUDE.md`.
- `docs/` described as "Private development documentation" — it is the
  *committed* documentation, 14 files, cited from 42 Python docstrings and
  validated by `lint_docs.py`. `.local/` is the gitignored one.
- The map omits `.claude/`, `examples/`, `graft/`, `endpoint/`, `build/` and
  `__main__.py`.
- `src/` described as holding "developer tools"; they are in `.local/scripts/`
  and `.claude/skills/*/scripts/`.

**What it does not say** (and nothing else always-loaded does): the three
verification commands; that `pytest tests/integration` bills the owner; where
branch work is recorded; that `scrydex.db` is 1.7 GB; which skill governs what;
that no formatter runs and `ruff format`/Black must never be adopted.

The first four are facts no model intelligence supplies. Enumerated with
evidence in `notes.md`.

Evidence: `audit.md` §3.3, §1.1; `notes.md`.

## 3. Proposed solution

A ~45-line file with four sections. Shape, not final text:

```markdown
# Scrydex.py — Project Context

Asynchronous Python SDK for the Scrydex API, with a SQLite cache that
reduces API calls. Python 3.12+. Three runtime dependencies: aiosqlite,
httpx, pydantic.

## Layout

| Path        | Holds                                              | Tracked |
|-------------|----------------------------------------------------|---------|
| `src/`      | The package. `src/scrydex/`, 231 modules           | yes     |
| `tests/`    | `unit/` free and offline; `integration/` costs money | yes   |
| `docs/`     | Committed reference documentation, cited by docstrings | yes  |
| `examples/` | Runnable usage examples, linted by CI              | yes     |
| `integrity/`| Secondary project: API data-integrity checks       | no      |
| `.claude/`  | Agent infrastructure: skills, memory, settings     | yes     |
| `.local/`   | Development notes, branch records, scratch scripts | no      |
| `graft/`    | Code-graph cache. Regenerable                      | no      |

## Verify

    ruff check src tests examples
    mypy
    pytest tests/unit -q --cov --cov-report=term-missing --cov-fail-under=97

These three are exactly what CI runs. Report a check as passing only if
it was run.

**`pytest tests/integration` spends the owner's Scrydex API credits.** CI
is built so it cannot; a local run can. The owner runs it by hand.
**`scrydex.db` is 1.7 GB** — never read it into context.

## Skills

| Working on | Load |
|---|---|
| Any Python in this repository | `python-standards` (its rules auto-load) |
| A branch: proposing, running phases, reviewing | `branch-workflow` |
| Creating, reviewing or retiring a skill | `agent-skills` |
| Delegating to a subagent | `agent-orchestration` |
| Ending a work session | `agent-retrospective` |

## Rules

`.claude/rules/` holds the standards, by applicability. `project/` is this
repository's; `python/`, `agents/` and `engineering/` are portable and are
not about this application. Python rules auto-load when a `.py` file is
opened — you do not route to them.

Branch work is recorded in `.local/claude/branches/<branch>/`:
`notes.md` (owner), `proposal.md`, `evidence.md`, `progress.md`, `report.md`.

No formatter runs here. `ruff format` and Black both strip the column
alignment `python-standards` mandates; neither is configured and neither
is to be adopted.

## Working with me

[sections 5 and 6 of the current file, kept close to verbatim]
```

**Integration with the target architecture.** This is the always-loaded tier of
`architecture.md` §6. Every line in it must be a project fact or an owner
preference; anything that is a workflow goes in a skill, anything that is a
standard goes in a reference, anything a check can enforce goes in `settings.json`
or CI.

| Component | Change |
|---|---|
| `.claude/CLAUDE.md` | **Replaced** — 104 lines → ~45 |
| Sections 1–4 | **Removed** — duplicate of an installed plugin |
| Sections 5–6 | **Preserved** |
| `README.md`, `docs/` | **Unchanged** |

## 4. Expected improvements

**Measurable:**

- `wc -l .claude/CLAUDE.md`: 104 → ~45. 59 always-loaded lines removed, on
  every session, for every task. Of those, 56 are the plugin duplicate.
- No run of five or more consecutive non-blank lines shared with any installed
  plugin skill, after normalizing line endings and heading depth.
- Six project facts move from "discoverable" to "stated", countable against the
  list in `notes.md`.

**Anticipated:**

- *Context consumption:* 104 lines to roughly 45, about 57%, in the one file
  that cannot be routed around. The absolute saving is small in tokens; its value is that it recurs
  unconditionally.
- *Output quality:* an agent that knows the three verification commands at turn
  one does not spend a turn finding them. Unmeasured.
- *Owner intervention:* the credit hazard and the 1.7 GB file become facts the
  agent holds rather than hazards the owner has to prevent. (`settings.json`
  does the actual preventing; this documents *why*.)
- *Reliability:* the skill routing table makes §6's "check whether an existing
  skill applies" actionable instead of aspirational.

**Explicitly not claimed:** no reduction in total session tokens — the
duplicated content was cheap; the point is that it bought nothing. No execution
time change.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Confirm sections 1–4 duplicate the plugin | **Code** | `diff` — already run |
| Decide whether the duplicated guidance should persist at all | **Owner** | They chose to add it |
| Decide which project facts belong in always-loaded context | **Agent**, proposing; **Owner**, approving | Judgment about what the next session needs |
| Verify every path in the layout table exists | **Code** | `check_infra.py` pass 2 |
| Verify the three commands are exactly CI's | **Code** | Compare against `ci.yml` |
| Write the prose | **Agent** | — |
| Confirm no line is shared with an installed plugin | **Code** | `diff` against each plugin `SKILL.md` |

**Converted to deterministic:** the duplication check (one `diff`, instead of a
reader noticing) and the layout-table accuracy check (`check_infra.py` pass 2,
instead of the table silently rotting as it already has).

**Must stay probabilistic:** choosing *which* facts earn always-loaded status.
That is the admission judgment, and the whole point of
`knowledge-separation.md` is that it cannot be computed.

**Must stay with the Owner:** removing guidance they deliberately installed, and
the final wording of §5, which is a statement about how they want to be worked
with.

## 6. Implementation plan

**Additions:** the Verify section, the Skills routing table, the branch-record
pointer, the no-formatter note.

**Modifications:** the title; the layout table (corrected and completed).

**Removals:** sections 1–4.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Confirm the duplication and present the diff to the owner | Diff output; D-1 answered |
| 2 | Draft the replacement; keep §5–6 near-verbatim | Side-by-side review |
| 3 | Verify every path in the layout table | `ls` each; later `check_infra.py` pass 2 |
| 4 | Verify the three commands match `ci.yml` exactly | `grep` the workflow |
| 5 | Confirm no line is shared with any installed plugin skill | `diff` against each |
| 6 | Replace the file in a single commit | `wc -l` ≈ 45 |

A single deliverable; splitting it would leave the file half-rewritten.

**Migration:** none. No file references `CLAUDE.md`'s section numbers. The
project instructions block in the system prompt updates on next session start.

**Testing:** steps 3–5 are the test, and all three are deterministic. There is
no behavioural test for always-loaded context short of a baseline/ablation run
(`agent-skills/references/testing.md`), which is **not** proposed here: the
removed content is a provable duplicate, so no ablation is needed to justify
cutting it.

**Documentation:** this file is the documentation. `architecture.md` §6 records
the budget.

## 7. Dependencies

- **Depends on** nothing. Implementable first and alone.
- **Coordinates with** `project-settings-and-permissions`: the credit hazard
  line states *why*; `settings.json` does the enforcing. Either order works;
  both referencing each other is correct.
- **Coordinates with** `branch-workflow-restoration`: the Skills table names
  `branch-workflow`. If that proposal is not implemented, drop that row rather
  than citing a skill that does not exist — `check_infra.py` pass 3 would
  otherwise flag it.
- **Coordinates with** `skill-inventory-cleanup`: the Skills table must not list
  `code-simplification`, and must use the final name for `agent-skills` (D-2).
- **Conflicts:** none.
- **Platform:** `CLAUDE.md` is read by the harness at session start. Its format
  is free-form markdown; nothing here depends on an undocumented feature.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Keep sections 1–4, delete only the directory map errors | Leaves ~45 duplicated always-loaded lines, which is the primary finding |
| Move sections 1–4 into a project skill | Recreates the duplication one level down, and the plugin would still compete with it |
| Replace sections 1–4 with a pointer to the plugin skill | The plugin is already discoverable, and `CLAUDE.md` citing an installed plugin ties project context to a user-level install `check_infra.py` cannot verify |
| Split into `CLAUDE.md` + an on-demand `project-facts.md` | ~45 lines does not need routing. Adding a hop for a file this small is the overengineering the brief warns against |
| Leave it | Every session pays for the duplicate and lacks the six facts |

**Costs and risks:**

- **Removing guidance the owner deliberately installed.** This is the real risk
  and it is why D-1 exists. The mitigation is factual: the identical content
  remains available as a skill, and `ponytail` enforces the strongest part of
  it unconditionally. If the owner wants it always-loaded regardless of the
  duplication, that is a legitimate answer and the file stays at 90 lines.
- **Cutting a fact that turns out to be needed.** Recoverable in one edit; a
  retrospective finding is the signal.
- **The layout table rots.** It already has. `check_infra.py` pass 2 is the fix,
  and it is why this proposal is better implemented after that one, though not
  blocked on it.

**Improving existing infrastructure instead?** This *is* the improvement — the
file exists and is being corrected, not replaced by a new mechanism.

## 9. Acceptance criteria

1. `wc -l .claude/CLAUDE.md` ≤ 55.
2. After normalizing line endings and heading depth, no run of five or more
   consecutive non-blank lines is shared with any installed plugin `SKILL.md`,
   checked with `diff --strip-trailing-cr --unchanged-group-format` against
   each. The normalization is load-bearing: CRLF alone made a first `diff` of
   `code-simplification` report zero shared lines on a file sharing 162.
3. Every path in the layout table exists (`check_infra.py` pass 2 clean).
4. The three verification commands are character-identical to the corresponding
   `ci.yml` run lines.
5. Every skill named in the Skills table exists under `.claude/skills/`
   (`check_infra.py` pass 3 clean).
6. Sections 5 and 6 of the current file are present in substance.
7. The credit-spend hazard and the `scrydex.db` size are both stated.
8. The file's title matches its filename.

All eight are deterministic. Criteria 3–5 become CI-enforced once
`infrastructure-integrity-checks` lands.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High per line.** The only file loaded unconditionally; currently half-wasted and missing the facts that matter most |
| Complexity | **Low.** One file, no code |
| Effort | An hour or two, most of it on what to include |
| Maintenance | **Low**, and lower than today once `check_infra.py` validates the table |
| Risk | **Low.** Reversible in one commit; the removed content remains available as a skill |
| Priority | **P1.** A quick win with compounding return. Best done after `check_infra.py` so criteria 3 and 5 are enforced rather than asserted |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Remove sections 1–4, given they duplicate an installed plugin skill? | Architectural + personal preference | **Remove.** Identical content remains available as `karpathy-guidelines`, and `ponytail` enforces its strongest part in every response. If the owner prefers it always-loaded anyway, keeping it is legitimate — it is their context budget |
| D-2 | Are the six proposed facts the right six? | Workflow preference | **Yes**, with the caveat that items 5–6 (skill routing, no-formatter) are pointers rather than facts. Drop either if the owner finds them redundant once the skills are discoverable |
| D-3 | Keep the title as `# AGENTS.md` (portability to other harnesses) or match the filename? | Implementation | **Match the filename.** If portability matters, the right move is an `AGENTS.md` that points here — not a mismatched title |
| D-4 | Should §5's wording change? | Personal preference | **No.** It is the owner's own statement of how they want to be worked with; reproduce it as written unless they say otherwise |

D-1 is the decision this proposal turns on. D-2 to D-4 are refinements.

## 12. References

**Source documents**

- `.local/claude/agent-rules.md` §Progressive Rule Loading — the "always
  loaded" tier definition
- `.local/claude/skills-vs-rules.md` — "Rules should be concise, explicit and
  actionable"
- `.local/claude/session-retrospection.md` §Context engineering — "What context
  did I load but never use?"

**Codebase**

- `.claude/CLAUDE.md` — the file under review
- `~/.claude/plugins/cache/karpathy-skills/andrej-karpathy-skills/1.0.0/skills/karpathy-guidelines/SKILL.md`
  — the source of sections 1–4
- `.github/workflows/ci.yml` — the authoritative verification commands and the
  credit policy
- `pyproject.toml` — `integration` and `credits(n)` markers
- `.claude/skills/python-standards/SKILL.md` §Precedence — the no-formatter rule
- `.claude/skills/agent-skills/references/knowledge-separation.md` — the
  admission criteria applied throughout

**Related proposals**

- `project-settings-and-permissions` — enforces the credit hazard this documents
- `infrastructure-integrity-checks` — enforces criteria 3 and 5
- `skill-inventory-cleanup` — determines the Skills table's contents
- `branch-workflow-restoration` — supplies one row of the Skills table

**Supporting evidence** — `audit.md` §3.3; `notes.md`.
