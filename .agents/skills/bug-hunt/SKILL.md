---
name: bug-hunt
description: >
  Plan, run or resume a bug sweep across a project, package or module. Use for a bug hunt, audit for bugs, checking hunt coverage or verifying reported issues in a project registry. Excludes diff reviews, debugging one failure and implementing fixes.
metadata:
  version: "2.1.0"
---

# Bug hunt

For an explicit project issues directory, HUNT-NNN.md or registry request,
follow references/project-hunt.md and references/registry.md, then stop.
Until cutover, use the legacy workflow below for local hunt directories and
ordinary sweeps without a registry request.

## Legacy workflow

Find problems, prove them, and track them in one document:

```
local/<project>/hunts/NNN/
├── findings.md          # Index and tracker. What the owner reads.
├── briefs/<area>.md     # One area's instructions. For agents only.
└── modules/<module>.md  # Evidence and fix for each finding. For agents only.
```

- **`findings.md` reads in this order:** Baseline, Areas, Skipped, Findings,
  Questions.
- **One hunt, one index.** Every bug is a row in `findings.md`. There is no second
  list, and nothing unproven is written down.
- **Hunts are independent.** IDs start at 01 in each. Do not read or refer to
  another hunt.
- **The owner approves the plan** before any agent starts.
- **Nobody checks their own work.** A second agent checks every finding.

| File | Written by | Holds |
|---|---|---|
| `findings.md` | You, through `findings.py`. By hand only: **Focus**, **Combined run**, **Baseline**, **Areas**, **Skipped** | Severity, status, order, questions, answers |
| `modules/<module>.md` | The area's hunter, then its verifier | Evidence, cause, fix and verdict. A finding is frozen once it has a verdict |
| `briefs/<area>.md` | The script | What one agent needs for its area |

**Command:** `bug-hunt <path> [--focus <topic>] [--agents <n>]`. At most `n`
agents run at once, 4 by default.
**Resume:** the same command. See **Resume**.

You are the main agent. You split the work, start agents, combine and report.
Never change source code or tests, commit, or start `bug-fix`.

`findings.py` below is `python .agents/skills/bug-hunt/scripts/findings.py`,
run from the repository root.

## 1. Prepare

1. Run `findings.py new local/<project>/hunts <path>`. It records the commit
   and refuses uncommitted changes in the path. If it refuses, ask the owner to
   commit them. Do not commit or stash them yourself. Write any focus under
   **Focus**.
2. Make a snapshot outside the repository, for every agent to read:
   `git worktree add --detach <dir> <commit>`. Build one environment for each
   supported Python, and one with the oldest supported dependencies.
3. Run the tests, type checks and linters on a copy of it. Then **break the
   copy on purpose and confirm the tests fail**: an editable install or a
   configured path can silently test the original. Start no agent until they do
   fail. Record the working commands under **Baseline**, the fast form of a slow
   one, and a last row for what this machine cannot test.
4. Fill in **Areas**, numbered from 1. An area is what one agent hunts:
   - Group related modules, up to about 1,000 lines. Split a large folder and join
     small ones. Never one agent per small module.
   - Name modules from the path of the hunt, such as `engine.hops`. A package name
     takes every module in it that no longer name claims.
   - **Depth:** `light` for constants, simple types and re-exports; `deep` for
     code that is complex, widely used, or handles credentials, stored data,
     input and output or concurrency; `standard` for the rest.
   - **Hunter** and **Verifier** name a model: `opus` for deep, `haiku` for light,
     otherwise `sonnet`. Leave **Fixer** as `none`: `bug-fix` fills it in.
   - For more than one area, add one whose module is `cross`: public names, the
     import map, and behavior that spans modules. Only it looks for `boundary`
     and `naming`.
   - Under **Skipped**, name the modules nobody will read, and why.
5. Run `findings.py prepare <run-dir>`. It writes the empty reports and the
   briefs, and fails until every module is in an area or skipped. Run it again
   after any change to the areas.

**Stop here.** Show the owner the areas with their size, depth and models, the
skipped modules and why, what cannot be tested, and how many agents will run. They
may change any of it. Only when they agree, run `findings.py approve <run-dir>`.

## 2. Hunt and verify

Areas are independent, so run them as a pipeline. Do not wait for all the
hunting to end: when a hunter hands back, start its verifier in the next free
slot. Start deep areas first. Use the models the owner approved.

| Agent | Reads |
|---|---|
| Hunter, one per area | `references/standards.md`, `references/hunting.md`, `assets/module-template.md` |
| Verifier, never the author | `references/standards.md`, `references/verifying.md`, `references/hunting.md` |

Give each agent the absolute paths of those files, its brief, the snapshot and
the run folder, and the `findings.py` command with the script's absolute path, to
be run from the repository root. Pass paths, not contents.

- One verifier can take several small areas, up to about ten findings.
- A module with no findings needs a verifier only if its area is deep. For
  others, set `Stage: verified` yourself.
- After each hand-back, and never before it, run `findings.py combine <run-dir>`.
  Hunted findings appear as `unverified`, so a stopped run still shows them.
- Two agents may report the same bug. Let them, and merge them in step 3.
- A verifier may add a finding. Another agent has to check it.
- If a verifier corrects the same mistake twice, or rejects over a quarter of an
  area, run `findings.py lesson <run-dir> "<text>"`. It goes into every brief.

Write to the owner only when a decision is needed, something goes wrong or an area
is verified, in a line or two.

## 3. Reconcile

Areas are checked apart, so problems between them show only here. Once every
report is verified:

1. **Merge duplicates.** Compare findings by cause and files, not by title. Keep
   the one with the fullest evidence. For each other:
   `findings.py set <file> <ID> --status duplicate --note "Repeats <ID>"`. Copy
   what only it has, such as another caller, into the kept one's `--note`.
2. **Set the order** between findings of different areas that change one file:
   `--depends` where a fix is wrong without the other, `--after` where it only
   goes second.
3. **Apply every sketch in one scratch copy**, with the recommended answers, and
   run the whole **Baseline**. Write the result after **Combined run**. Prove a
   problem this shows, and add it with `findings.py add`. Another agent checks it.
4. If an open proposal covers a finding, set `--question` to ask which one wins.
5. Every title must make sense to the owner without opening the report.
6. Run `findings.py complete <run-dir>`. It fails while a report is not verified,
   a finding is `unverified`, or **Combined run** is empty.
7. Remove the snapshot.

## 4. Hand over

Report once: findings by severity, the worst problems in plain words, what was
rejected and why, the modules skipped, what could not be tested, and the
questions in two groups:

1. **Changes something that works today.** Give each choice and what it breaks.
2. **The rest**, which one reply can accept.

The owner can answer in `findings.md` or in chat; record chat answers with
`--answer`. "Accept the recommendations" answers them all. **Never answer for the
owner.** When the answer confirms today's behavior is right, also set
`--status declined --note <reason>`.

Then stop. Fixing starts only when the owner asks for `bug-fix`.

## Status

The status is in `findings.md` only. The script refuses any other move.

| Status | Meaning | Next |
|---|---|---|
| `unverified` | Reported, not checked | A verdict, through `combine` |
| `open` | Confirmed. With no answer to its question, it waits | Any below |
| `rejected` | Checked, and not a real bug | |
| `duplicate` | Repeats another finding, named in the note | `open` |
| `declined` | The owner confirms today's behavior is right | `open` |
| `deferred` | Real, but not now | `open` |
| `blocked` | `bug-fix` could not fix it | `open` |
| `stale` | The code no longer has it | |
| `fixed` | Committed | |

## Resume

Run `findings.py check <run-dir>`. Trust the files over memory.

| Hunt or module is | Do |
|---|---|
| `prepared` | Ask the owner to approve the areas |
| `todo` | Hunt it, keeping findings already in the report |
| `hunted` | Verify the findings with no verdict |
| `verified` | Combine it, then go on with step 3 |

Recreate the snapshot from **Commit** if it is gone.

## Scripts

`scripts/findings.py` is the only command. **Every word, column, field and limit
is in `scripts/constants.py`**, so change one there, and in the matching template
in `assets/` if it is a field or a column. Never change them while a hunt runs.

| Module | Holds |
|---|---|
| `scripts/document.py` | Reading and writing headers, sections and tables |
| `scripts/finding.py`, `scripts/entry.py`, `scripts/area.py` | One finding, one row of the tracker, one area |
| `scripts/tracker.py`, `scripts/areas.py` | The tables of `findings.md` |
| `scripts/repo.py` | Git, and the modules of the scope |
| `scripts/checks.py` | What a report must have |
| `scripts/prepare.py`, `scripts/collect.py`, `scripts/lanes.py` | Setting up, collecting, and planning the fixes |

All are covered by `scripts/test_findings.py`. The scripts fill in
`assets/findings-template.md`, `assets/module-template.md` and
`assets/brief-template.md`.

| Command | Does |
|---|---|
| `new <hunts-dir> <path>` | Create the next run |
| `prepare <run-dir>` | Check **Areas**, and write the reports and briefs |
| `approve <run-dir>` | Record the owner's approval and start the hunt |
| `lesson <run-dir> <text>` | Add a repeated mistake to every brief |
| `check <run-dir or reports>` | List format problems and unfinished modules |
| `combine <run-dir>` | Bring the reports into `findings.md`. A row that has its verdict is never changed |
| `complete <run-dir>` | Combine, check, mark the hunt complete |
| `add <findings.md> <draft.md>` | Number drafted findings and add them as `unverified`, also after the hunt is complete |
| `show <findings.md> <ID>...` | Print the baseline, and the state and report of only those findings |
| `set <findings.md> <ID>... --<field> <text>` | Change tracked fields. `--commit` takes several hashes and refuses one that is not on the branch checked out where the file is |
| `assign <findings.md> <area>... --fixer <model>` | Record the model that fixes an area |
| `plan <findings.md> [--only <severities or IDs>]` | Print parallel lanes for `bug-fix`, with the model for each batch |

Exit `0` is clean, `1` lists problems and writes nothing, `2` is bad usage. No
command judges whether a finding is true.

## Done when

- `findings.py complete` exits 0.
- The source and tests are unchanged.
- The report names every skipped module, what could not be tested, and every open
  question.
