---
name: better-memory
description: >
  Saves and retrieves durable knowledge across tasks with its source, scope and
  qualifications. Use when asked to remember, save or recall something, when a
  hard-won discovery or recurring lesson would otherwise be rediscovered, when
  starting a task that earlier findings may inform, or when a stored note is
  stale, duplicated or too broad. Not for execution progress or resume state,
  or for repeating what project docs already say.
metadata:
  version: "1.0.0"
---

# Better Memory

Store what a later agent would have to rediscover, with enough context to tell
whether it applies. A memory informs judgment. It is never proof of progress,
and never overrides current project policy or live evidence.

## Capture (Agent)

Capture a discovery when you make it, while the evidence is at hand.

1. Skip it if an authoritative document already says it, it only matters to this
   step, or it is a guess. Never store credentials, transcripts, raw logs or
   unneeded personal data.
2. Use the narrowest scope that fits: `task`, then `project`, then `global`.
   Global needs authorization and sources that can be shared everywhere the entry
   will be read.
3. Write one claim with its version or condition. Link its source.
4. Mark it `supported` only when a source or observation backs it. Otherwise use
   `provisional`, or leave it unstored.

Read `references/classifying-knowledge.md` when scope or confidence is unclear,
notes conflict, or you are promoting or archiving.

```json
{
  "statement": "The staging status endpoint accepts a correlation reference.",
  "scope": "project",
  "project_id": "catalog",
  "confidence": "supported",
  "source_refs": ["docs/runbook.md#status"],
  "applicability": "import service v3",
  "verified_at": "2026-01-15T10:30:00Z"
}
```

Include `project_id` for project and task scope, and `task_id` for task scope
only. Set `verified_at` only for an evidence check that really happened. The full
format is in `references/shared-formats.md`.

## Retrieve (Agent and Code)

1. Search by the most distinctive concept. Matching is on whole words, so `job`
   does not find `jobs`. Try the other form before concluding nothing exists.
2. Select what applies to this task. Check its conditions against the current
   version.
3. Return to the source before relying on a volatile or consequential claim.
4. When you pass an entry on, keep its ID and qualifiers.

## Store (Code)

`python <skill-dir>/scripts/memory.py [--db PATH] [--project ID [--task ID]] COMMAND`

The private database path comes from the user-level `BETTER_MEMORY_DB` setting,
or from `--db`, which wins. If neither is set, ask for a path. Do not pick one.
Pass the project and task you are authorized for on every command.

| Command | Effect |
|---|---|
| `add CANDIDATE` | Stores a JSON candidate file. Returns the existing entry if it already makes the same claim. |
| `search QUERY [--limit N] [--include-provisional]` | Ranks by matching words. `project_has_entries` separates an empty project from a poor query. |
| `list --scope SCOPE [--limit N] [--state STATE]` | Inventories one scope. If `truncated` is true, raise the limit and repeat. |
| `get ID [--include-provisional] [--history]` | Returns one entry. `--history` allows archived ones. |
| `set ID REVISION CANDIDATE` | Replaces the content of the same claim. Confidence sets whether it is active. An omitted `verified_at` is kept. |
| `archive ID REVISION REASON` | Hides an entry and keeps its history. |

The report has `status`, `data` and `error`. Exit 0 is `ok`. Exit 1 is `invalid`,
including an entry that is missing or not visible. Exit 2 is `unavailable`,
including a store that does not exist yet, which `add` creates. Exit 3 is
`conflict`: read the entry again before retrying.

Scope filters are not access control. Use separate files for separate audiences.
If the store cannot be used, look in existing project sources and return the
candidate to the caller as **not stored**.

## Maintain (Agent)

- Correct a stale entry after checking its source. A different claim gets a new
  entry, and the old one is archived as superseded.
- At task close, list the task's entries in full. Archive each one unless it is
  still useful and authorized for a wider scope.
- Delete only when the owner authorizes it.
