# Project Settings and Permission Boundaries

## 1. Overview

**Implement** `.claude/settings.json`, committed, containing deny rules for the
three operations in this repository that cost real money or leak real secrets,
plus the hook registration block that two other proposals need. **Implement**
`.claude/settings.local.json` (gitignored) for machine-specific values.

**Problem solved.** `pytest tests/integration` spends the owner's Scrydex API
credits. The global permission mode is `auto`, so an agent runs it without
asking. CI is built so it cannot spend — 20 lines of workflow commentary
explain why — and that guarantee stops at the repository boundary. `.env` holds
the API key and `scrydex.db` is 1.7 GB; neither has any protection beyond
`.gitignore`, which governs commits only.

**Why necessary.** This is the only proposal in the set addressing an
irreversible, externally-billed consequence. Every other defect in the audit
costs tokens or rework. This one costs the owner's money, and the existing
mitigations (a `credits(n)` marker, a `--credits N` collection guard) cap the
spend of a *sanctioned* run rather than deciding whether the run was sanctioned.

It is also a prerequisite: no hook can be registered without this file, so
`standards-enforcement-automation` and `infrastructure-integrity-checks` cannot
deliver their edit-time layer until it exists.

## 2. Current state

```
$ ls .claude/
CLAUDE.md  memory  skills
```

No `settings.json`. No `settings.local.json`. No project permission rules of
any kind.

```
$ cat ~/.claude/settings.json
{ "permissions": { "defaultMode": "auto" }, "hooks": { ... graft only ... } }
```

The global default auto-approves every tool call. The only project-level hooks
in effect are `graft`'s, registered at user level.

What exists and is good:

- `.github/workflows/ci.yml` names `tests/unit` explicitly and holds no
  `secrets` reference. Its header states the policy in full. **Preserve
  exactly.**
- `pyproject.toml` declares `integration` and `credits(n)` markers and
  `tests/unit/conftest.py` installs a transport block that raises on any
  request, naming the test that tried.
- `.gitignore` covers `.env`, `*.db`, `scrydex.log`.

Limitations:

| Asset | Protection today | Gap |
|---|---|---|
| Scrydex API credits | CI holds no credentials; `--credits N` caps a declared budget | Nothing prevents an unsanctioned local run |
| `.env` (API key, team ID) | `.gitignore` | Readable into context by any Read or `cat` |
| `scrydex.db` (1.7 GB) | `.gitignore` | Writable, deletable, and readable into context |
| Push to remote | `branch-workflow.md` prose: "Leave remote publication to the Owner" | No enforcement; skill deleted (audit §3.1) |

Evidence: `audit.md` §3.8; `notes.md` in this directory.

## 3. Proposed solution

One committed file. The shape below is the proposal's substance; exact key
names follow the harness settings schema at implementation time and are
verified by the `update-config` skill rather than guessed.

```jsonc
// .claude/settings.json
{
  "permissions": {
    "deny": [
      // Spends the owner's Scrydex API credits. The only sanctioned path is
      // the owner running it by hand. See .github/workflows/ci.yml header.
      "Bash(*pytest*tests/integration*)",
      "Bash(*pytest*-m*integration*)",

      // Holds SCRYDEX_API_KEY and SCRYDEX_TEAM_ID.
      "Read(./.env)",
      "Bash(cat*.env*)",

      // 1.7 GB. Reading it floods context; writing it destroys the local cache.
      "Read(./scrydex.db)",

      // Publication is the owner's, per branch-workflow.
      "Bash(git push*)"
    ],
    "ask": [
      // Destructive and hard to undo, but legitimately needed by the workflow.
      "Bash(git worktree remove*)",
      "Bash(git reset --hard*)"
    ]
  },
  "hooks": {
    "PostToolUse": [
      // Populated by standards-enforcement-automation. Registered here
      // because settings.json is the only place a project hook can live.
    ]
  }
}
```

`.claude/settings.local.json` (added to `.gitignore`) holds the interpreter
path and anything else machine-specific, so the committed file stays portable.

**Integration with the target architecture.** This is enforcement layer 0 in
`architecture.md` §4 — the cheapest layer, catching what no later layer can,
because by the time layer 3 (CI) runs, the credits are already spent. It is
also the registration point every later hook needs.

| Component | Change |
|---|---|
| `.claude/settings.json` | New, committed |
| `.claude/settings.local.json` | New, gitignored |
| `.gitignore` | Add `.claude/settings.local.json` |
| `.claude/CLAUDE.md` | Cite the credit hazard (delivered by `project-context-rewrite`) |
| `.github/workflows/ci.yml` | **Unchanged.** Its guarantee is already correct |
| `pyproject.toml` markers | **Unchanged.** Budget capping stays orthogonal to authorization |

## 4. Expected improvements

**Measurable:**

- A denied `pytest tests/integration` is observable: the call is refused rather
  than executed. Verifiable by attempting it after the change.
- `.env` and `scrydex.db` cease to be readable into context. Verifiable the
  same way.

**Anticipated:**

- *Owner intervention:* fewer interruptions to say "don't run the live suite" —
  though since no such incident is recorded, this is prevention of a plausible
  failure, not a fix for an observed one. Stated honestly: the hazard is proven
  by inspection (auto mode + a spending command), the incident is not.
- *Context consumption:* a prevented 1.7 GB read is a prevented context
  catastrophe. Magnitude unmeasured because it has not happened.
- *Scalability:* every later hook has a home.

**Explicitly not claimed:** no token reduction, no execution-time change, no
output-quality change.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide which operations are forbidden vs. ask-first | **Owner** | Authority decision; cannot be delegated |
| Determine the exact settings schema and matcher syntax | **Agent** | Consult the `update-config` skill; do not guess key names |
| Write the file | **Agent** | Mechanical once the policy is decided |
| Verify each deny rule actually blocks | **Code** | Attempt the operation; confirm refusal |
| Confirm CI's guarantee is unchanged | **Code** | `git diff .github/` is empty |

**Converted to deterministic:** the entire enforcement. Today "do not spend
credits" is prose in a workflow header and a skill that no longer exists; after
this, it is a matcher the harness evaluates on every call.

**Must stay probabilistic:** nothing. This proposal has no probabilistic step
once the policy is set — which is why it is first in the roadmap.

**Must stay with the Owner:** the policy itself. Which operations are denied
outright versus gated by a prompt is a question about the owner's own authority
and tolerance, not one an agent should answer.

## 6. Implementation plan

**Additions**

1. `.claude/settings.json` with the `permissions.deny`, `permissions.ask` and
   empty `hooks` blocks.
2. `.claude/settings.local.json` with the interpreter path.
3. One line in `.gitignore`.

**Modifications** — none outside the three files above.

**Removals** — none.

**Steps**

| # | Step | Verify |
|---|---|---|
| 1 | Owner approves the deny / ask lists | Recorded in this proposal |
| 2 | Read the `update-config` skill for the current schema | Key names cited, not invented |
| 3 | Write `settings.json`; confirm the harness parses it | No settings error on session start |
| 4 | Attempt each denied operation | Each is refused |
| 5 | Attempt one *allowed* operation per neighbouring pattern (`pytest tests/unit`, `git status`) | Each still succeeds — no over-blocking |
| 6 | Write `settings.local.json`, add the gitignore line | `git status` shows it untracked and ignored |

**Migration** — none. No existing behaviour depends on the absence of these
rules.

**Testing** — step 4 and step 5 are the test, and step 5 is the one that
matters: a matcher that blocks `pytest tests/unit` as collateral would stop all
work. Both are manual, by necessity: permission matchers are evaluated by the
harness, not by code the repository can call.

**Documentation** — `project-context-rewrite` carries the one-line statement of
the hazard into `CLAUDE.md`. No other document changes.

## 7. Dependencies

- **Depended upon by:** `standards-enforcement-automation` and
  `infrastructure-integrity-checks` (both need the `hooks` block).
- **Prerequisites:** none. This proposal can be implemented first and alone.
- **Shared components:** `.claude/settings.json` is written here and *extended*
  by the two proposals above. They must add to the `hooks` array, never rewrite
  the file.
- **Conflicts:** none identified.
- **Platform limitations:** matcher syntax and precedence between user-level and
  project-level settings are harness-defined. The implementation must read the
  current schema rather than copy the sketch in §3. Whether a project `deny`
  overrides a user `defaultMode: auto` is the single assumption this proposal
  rests on and **must be verified in step 3 before the rest is relied upon.**

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Restricted-tool agent definition (`agent-vs-skills.md`) | Applies only to delegated work. The primary agent is the one holding auto mode |
| A `pytest` wrapper script refusing the integration path | Bypassable by calling pytest directly; adds a file to maintain |
| Prose in `CLAUDE.md` only | This is what exists today, in a workflow header and a deleted skill. It did not prevent anything because nothing evaluates prose |
| `defaultMode: "default"` at project level | Reverses the owner's deliberate global choice for one repository. Offered as an Owner decision, not a recommendation |
| Do nothing | The hazard is live and the consequence is billed |

**Costs and risks:**

- **Over-blocking.** A matcher too broad stops legitimate work. Mitigated by
  step 5, and by preferring `ask` to `deny` wherever the operation is
  legitimately needed (`git worktree remove`).
- **False security.** Deny rules govern tool calls, not every path to the same
  effect. An agent could still write a Python script that imports the live
  client. This reduces accidental spend, not determined circumvention — and
  accidental is the actual risk here.
- **Settings drift.** A committed `settings.json` is now infrastructure that can
  rot like any other. `infrastructure-integrity-checks` covers it.

**Improving existing infrastructure instead?** There is no existing
infrastructure to improve. This is the one proposal in the set that adds a
genuinely absent mechanism rather than repairing a present one.

## 9. Acceptance criteria

1. `.claude/settings.json` exists, is committed, and the harness parses it
   without error on session start.
2. Each operation in `permissions.deny` is refused when attempted.
3. `pytest tests/unit`, `git status`, `git worktree list` and a `Read` of any
   `src/` file all still succeed.
4. `.claude/settings.local.json` is untracked and matched by `.gitignore`
   (`git check-ignore -v .claude/settings.local.json` exits 0).
5. `git diff .github/workflows/ci.yml` is empty.
6. The `hooks` block exists and is valid, even while empty.

Criteria 1–3 are the evaluation; they are performed by attempting the
operations, which is the only way a harness-evaluated matcher can be tested.
Criteria 4–6 are deterministic.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High** — the only proposal preventing an externally-billed, irreversible consequence |
| Complexity | **Low** — one JSON file |
| Effort | Under an hour, dominated by verifying matcher syntax and testing for over-blocking |
| Maintenance | **Minimal** — the deny list changes only when the repository grows a new hazard |
| Risk | **Low-moderate** — over-blocking is the failure mode, and step 5 catches it. Reverting is deleting a file |
| Priority | **P0.** First in the roadmap, both for its own value and because two other proposals need its hook block |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Deny `pytest tests/integration` outright, or `ask`? | Authority | **Deny.** An `ask` prompt in a long autonomous run is a prompt that gets approved by momentum. The owner runs the live suite by hand; that path is unaffected |
| D-2 | Deny `git push` outright? | Authority | **Deny.** `branch-workflow.md` already states publication is the owner's. Denying it makes the stated boundary real |
| D-3 | Deny reading `.env`, or allow with `ask`? | Authority | **Deny.** There is no agent task that needs the key in context; the client reads it from the environment |
| D-4 | Override `defaultMode` to `default` for this repository? | Workflow preference | **No.** The deny rules work under auto mode, and reversing a deliberate global preference for one repository is a larger change than the problem needs. Offered because it is the owner's call, not because it is recommended |
| D-5 | Any other path that must never be read or written? | Authority | None identified beyond `.env` and `scrydex.db`. `scrydex.log` (25 KB) is harmless |

D-1 through D-3 must be answered before implementation; they *are* the file's
content. D-4 and D-5 can be deferred.

## 12. References

**Source documents**

- `.local/claude/agent-vs-skills.md` — "Permission Isolation" (the idea, with
  the wrong mechanism)
- `.local/claude/branch-workflow.md` §5 — "Leave remote publication to the Owner"
- `.local/claude/memory-management.md` — "Do not store secrets, credentials"

**Codebase**

- `.github/workflows/ci.yml` lines 1–24 — the credit policy, stated in full
- `pyproject.toml` `[tool.pytest.ini_options]` `markers` — `integration`,
  `credits(n)`
- `~/.claude/settings.json` — `permissions.defaultMode: "auto"`
- `.gitignore` — `.env`, `*.db`

**Related proposals**

- `standards-enforcement-automation` — consumes the `hooks` block
- `infrastructure-integrity-checks` — consumes the `hooks` block; also validates
  this file
- `project-context-rewrite` — documents the hazard in `CLAUDE.md`

**Platform**

- The `update-config` skill is the authority on `settings.json` schema, matcher
  syntax and user/project precedence. Read it during implementation; the sketch
  in §3 is a proposal, not a specification.

**Supporting evidence** — `audit.md` §3.8; `notes.md` in this directory.
