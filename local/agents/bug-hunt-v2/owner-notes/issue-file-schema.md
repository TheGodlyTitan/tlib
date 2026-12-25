# Issue file schema

One file per finding. The frontmatter holds what scripts read and people filter
by. The body holds the argument: what is wrong, the proof, and the fix.

## Layout

```text
<run>/
├── findings.md                  the tracker
├── modules/
│   └── adapters.fields.md       one per module: its stage, and what was checked
└── issues/
    ├── adapters.fields-01.md    one per finding
    └── adapters.fields-02.md
```

A module with no findings still has its module file, so "clean" and "not hunted
yet" never look the same.

## Issue frontmatter

Every field is always present, in this order.

| Field | Value | Meaning |
|---|---|---|
| `id` | `<module>-<NN>` | The file name without `.md`. The module is where it was filed, which can differ from where the fault is |
| `title` | text | The problem in one line: what goes wrong, and when |
| `severity` | `serious`, `high`, `medium`, `low` | How bad it is |
| `type` | one type, listed below | What kind of problem it is |
| `verdict` | `unverified`, `confirmed`, `rejected`, `duplicate` | What the verifier decided |
| `where` | `path:line` | The line at fault |
| `symbol` | name | The function, method or class at fault |
| `files` | list of paths | Every file the fix is expected to change, tests included. At least one |
| `depends` | list of IDs | Findings that must be fixed first |
| `after` | list of IDs | Findings to fix earlier if both are being fixed, but not required |
| `known_as` | list of IDs | Earlier names for it, such as an Unproven entry |
| `question` | text | A decision only the owner can make, with a `Recommended:` answer |
| `note` | text | Why it is `rejected`, or the ID a `duplicate` repeats. Required for both |

**Types:** `bug`, `contract`, `boundary`, `naming`, `simplicity`, `performance`,
`test`, `security`, `concurrency`, `resource`, `compatibility`, `typing`,
`docs`, `other`.

### Writing values

- Text (`title`, `question`, `note`) always goes in double quotes, because a
  backtick or colon can break unquoted YAML. Write a `"` inside as `\"`.
- Paths, IDs and words have no quotes or backticks.
- Lists have one item per line. An empty list is `[]`, and empty text is `""`.
- Paths start at the repository root and use `/`.
- No nesting, so a short script can read it without a YAML library.

## Issue body

All seven sections, in this order. The title is in the frontmatter only.

| Section | Holds | Labelled points |
|---|---|---|
| `## Problem` | What goes wrong, in plain words | **Actual**, **Expected**, **Who meets it** |
| `## Evidence` | A complete script, its real output, and the versions it ran on | |
| `## Cause` | The code at fault, and how a caller reaches it | |
| `## Context` | What a fixer must know before changing it | **Callers**, **Same fault elsewhere**, **Must keep working**; if needed, **History**, **Order** |
| `## Fix` | The change, as code | **Tried**, **Behavior changes**, **Trade-offs**, **Rejected** |
| `## Test` | The test to add, where, and what it must catch | |
| `## Verified` | What the verifier ran and saw. Empty while `unverified` | |

An issue is read alone, often by an agent given nothing else. Name other
findings by ID, never as "the finding above" or "this report".

## Module file

| Field | Value | Meaning |
|---|---|---|
| `module` | name | The file name without `.md` |
| `file` | path | The source file it covers |
| `stage` | `todo`, `hunted`, `verified` | How far the hunt has come |

The body has one section, `## Checked`: what was looked at and found sound. It
does not list the issues, since their IDs already start with the module's name.

## Rules a script can check

1. `id` matches the file name, and its module has a module file.
2. Every field is present, and each fixed-choice value is one of those listed.
3. Every folder named in `files` exists.
4. Every ID in `depends` and `after` exists, and following them never leads back
   to the same issue.
5. A `question` contains `Recommended:`.
6. `rejected` and `duplicate` have a `note`, and a duplicate's names a real ID.
7. All seven sections are there, and only `Verified` may be empty, only while
   `unverified`.
8. No issue is `unverified` once its module is `verified`.

## Template

````markdown
---
id: <module>-<NN>
title: "<what goes wrong, and when>"
severity: <severity>
type: <type>
verdict: unverified
where: <path>:<line>
symbol: <name>
files:
  - <path>
depends: []
after: []
known_as: []
question: ""
note: ""
---

## Problem

<What goes wrong, in plain words.>

- **Actual:** <what happens>
- **Expected:** <what should happen, and what says so>
- **Who meets it:** <a named caller, example or API, and why that severity>

## Evidence

```python
<a complete script>
```

```text
<its real output>
```

<The versions it ran on.>

## Cause

<The lines at fault, and how a caller reaches them.>

## Context

- **Callers:** <who uses this code>
- **Same fault elsewhere:** <where, or none>
- **Must keep working:** <behavior the fix could break>

## Fix

```python
<the change>
```

- **Tried:** <yes or no, and the result>
- **Behavior changes:** <what callers will notice>
- **Trade-offs:** <what it costs>
- **Rejected:** <other fixes, and why not>

## Test

<The test to add, where, and what it must catch.>

## Verified
````