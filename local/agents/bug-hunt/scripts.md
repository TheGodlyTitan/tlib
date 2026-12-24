# Bug hunt scripts

Scripts do the counting, listing and format checks, so no agent spends tokens
on them or gets them wrong. They never judge whether a finding is true.

## Rules for every script

- Python standard library only, so it runs under any agent.
- Run from the repository root.
- Write only the file named under **Writes**. Never touch source or reports.
- Same input gives the same output, apart from the generated time.
- Write to a temporary file, then rename it, so a stopped run leaves no half file.
- Print one problem per line: `<file>:<line>: <what is wrong>`.
- Exit `0` for clean, `1` for problems found, `2` for bad usage or unreadable input.

## Layout

| File | Purpose |
|---|---|
| `report_format.py` | The one parser and list of allowed values, used by the others |
| `inventory.py` | List the modules |
| `check_report.py` | Check the format of reports |
| `build_status.py` | Build `status.md` |
| `mutate.py` | Apply one change to a copy and run the tests |
| `context.py` | Gather what one assignment needs |

Keep the report layout in `report_format.py` only. If the template changes,
this is the one script to edit.

## 1. `inventory.py`

```
python inventory.py <package> --path <path> --run <run-dir>
```

**When:** during Prepare.
**Writes:** `<run-dir>/modules.json`

For each module in the package, record:

| Field | Source |
|---|---|
| `module` | Dotted name |
| `path` | Path from the repository root |
| `in_scope` | Whether this run reviews it |
| `area` | `null`, set by the main agent |
| `lines` | Line count |
| `used_by` | How many package modules import it, following re-exports |
| `depth` | `null`, set by the main agent |
| `assignment` | `null`, set by the main agent |

- Read imports with `ast`. Do not import the package.
- List skipped files and why, such as an `__init__.py` that only re-exports.
- On a rerun, keep `area`, `depth` and `assignment`.
- Report modules that were added or removed since the last run.

## 2. `check_report.py`

```
python check_report.py <run-dir> [<report>...]
```

**When:** a reviewer runs it on each report before finishing. A verifier runs
it again after editing. With no report named, it checks all of them.
**Writes:** nothing.

Report a problem when:

- **Frontmatter:** a field is missing, a value isn't allowed, or `module`
  doesn't match the filename.
- **Commit:** it differs from the one in `progress.md`.
- **Findings:** an ID is repeated or doesn't match the module, or a required
  field or part is missing or still holds a `<placeholder>`.
- **Fix in:** it isn't a module in `modules.json`.
- **Summary:** its rows don't match the findings below it.
- **Verdict:** it says `sound` with open findings for this module, or anything
  else with none.
- **Status:** the report says `verified` but a finding says `unverified`.
- **Links:** `duplicate of` names a missing ID.
- **Decision:** it says `yes` with no question or default.
- **Minor:** an ID is repeated or badly formed.
- **Patch:** a finding with a code fix has no patch file.
- **Mutations:** tried isn't caught plus survived, or a survivor has no outcome.
  Light and standard modules may say `none`.

An **open** finding is one that isn't `rejected` or `duplicate of`.

## 3. `build_status.py`

```
python build_status.py <run-dir>
```

**When:** before each verification batch, before combining, and on resume.
**Writes:** `<run-dir>/status.md`

Sections, in order:

1. **Counts:** modules in scope (total, todo, reviewed, verified), open findings by
   severity, rejected, duplicates, minor, unproven and decisions needed.
2. **Problems:** everything `check_report.py` finds, plus:
   - a module in scope with no report
   - a report for a module outside the scope
   - a `Depends on` or `Covers` ID that doesn't exist in any report
   - once `findings.md` exists, a finding missing from its index, listed twice
     or linked to the wrong report
3. **High and medium findings:** ID, title, severity, status.
4. **Findings by `Fix in`:** every open finding, grouped by the module to change.
5. **Possible duplicates:** open findings from different reports with the same
   `Fix in` and the same symbol in `Where`. A hint for the verifier only.
6. **Modules in scope:** module, area, lines, used by, depth, status, verdict, high, medium, low.

Counts include only open findings, except where a line says otherwise.

## 4. `mutate.py`

```
python mutate.py <run-dir> --patch <file> --test "<command>"
```

**Writes:** a temporary copy only.

Copy the package, apply the patch, run the command against the copy and report
`caught` or `survived`. First confirm the tests really import the copy: break
it on purpose and stop if they still pass. The same command checks all the fix
patches together.

## 5. `context.py`

```
python context.py <run-dir> <module>...
```

**Writes:** `<run-dir>/context/<first-module>.md`

For the given modules, list their callers and the known-work entries that name
them or their files.

Fake servers and clients depend on the project, so the main agent writes those
in `<run-dir>/bench/` and they are not part of the skill.

## Not scripted

| Work | Why |
|---|---|
| Choosing areas, depth and assignments | Needs judgment |
| Merging duplicates and resolving conflicting fixes | Needs judgment |
| Writing `findings.md` and `progress.md` | Written by the main agent |
| Running the baseline | Commands differ for each project |

## Tests

- One valid report that passes.
- One broken report for each problem above, each failing with that message.
- A small sample package for `inventory.py`, including a re-export and a
  relative import.
- A sample run folder with expected `status.md` output.

## Build order

1. `report_format.py` and `check_report.py`, to settle the template
2. `inventory.py`
3. `build_status.py`