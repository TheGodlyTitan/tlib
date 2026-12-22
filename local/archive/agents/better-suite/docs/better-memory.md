# Better Memory

Better Memory preserves useful knowledge across tasks and retrieves it with its source, scope, and qualifications. Use it for a durable discovery, recurring lesson, or authorized preference that a later agent would otherwise have to rediscover. It prevents a narrow observation from returning as a general project rule.

## Why build it

A staging status endpoint may be reliable for one project and absent in another. An unscoped note can make the next agent query the wrong service or assume behavior that its project never promised. The workspace has `.claude/memory/` and retrospective reports, but no installed skill owns scoped capture and lookup. The build needs a compact store, simple retrieval, and guidance on when a note earns persistence. Maintenance is chiefly correcting stale knowledge and verifying scope filters. Keep using project docs or native memory if they already make useful facts easy to find with adequate boundaries and provenance.

## Scope and invocation

Own durable learned entries, their identities, provenance, applicability, search, consolidation, and archival. Follow the [saved-state rules](../MAP.md#saved-state). A memory is context for judgment. Current requirements and policies remain with their sources and live task observations govern progress. Execution state remains in its authoritative plan or recovery record. Keep useful knowledge with sources and qualifiers, and correct stale entries after checking the source. The consumer decides what enters active context.

Load to capture a supported discovery, retrieve relevant history for a new task, or correct a stale memory. Skip for ordinary file discovery, one-off reasoning, and duplicating an existing authoritative document. Treat a plausible but useful unverified observation as provisional. Skip temporary guesses and sensitive payloads. Use the narrowest relevant scope: task for a discovery expected to matter only within the same task, project for a product-specific fact, or global for authorized reusable knowledge whose supporting references can also be shared across the intended contexts.

## Workflow

1. **Agent** captures a significant discovery when it is made, while the evidence is available. Prefer linking to the authoritative source. Record scope, confidence, applicability, and `verified_at` only when an evidence check supports it. Use the [knowledge entry format](../MAP.md#knowledge-entry). Keep uncertain candidates provisional within authorized scope, or leave them unstored.
2. **Code** validates the candidate and stores it or returns an exact duplicate. **Agent** resolves semantic duplicates or contradictions after comparing sources. Preserve version qualifiers and historical evidence. Review a wider scope or a transfer to a different store with the owner when authorization is needed. Archive superseded entries instead of silently replacing one claim with a different one. Keep task-scoped knowledge only while useful and archive it at task close unless its relevance and authorization support promotion.
3. **Agent and code** retrieve within an authorized project and task. Query by a discriminating concept. The store filters before returning results, then the agent selects relevant entries, checks applicability to the current task, and revisits authoritative evidence for volatile or consequential claims. If the result is used in a worker brief or a resumed task, carry its reference and qualifier along with the relevant statement.

See the [relationship map](../MAP.md#relationships). The skill works from the authorized task, local sources, and a writable private store. Without a retrospective, use an observed discovery directly. Without verification, use a supported project source or keep the claim provisional. If the store or runtime cannot be used, retrieve relevant information from existing authoritative sources and return any candidate to the caller as unstored. The core uses no native memory, embeddings, or host-specific hooks.

## Components and persistence

The future `SKILL.md` carries capture, retrieval, and revalidation rules. Load `references/classifying-knowledge.md` when deciding scope or confidence, comparing conflicting notes, promoting cross-project knowledge, or archiving. Include cases where a project rule changes, a useful observation is provisional, and an owner preference has an authoritative source.

Use `scripts/memory.py [--db PATH] COMMAND` with Python 3.11+ standard library and local SQLite. Every agent checks the user-level environment setting `BETTER_MEMORY_DB` for an explicitly configured private database path. `--db` overrides it. If neither is supplied, require a path. Use separate stores and filesystem access controls for separate audiences. Scope filters are not authorization. Keep credentials, transcripts, raw logs, and unnecessary personal data out of entries.

Use `--project ID` and optionally `--task ID` to supply the current scope context for every command. A task ID requires a project ID. For `add` and `set`, the scope keys in the candidate must match the context for that scope.

- `add CANDIDATE` reads UTF-8 JSON in the shared candidate format. It inserts an active supported entry or a provisional entry with generated ID and timestamps. Normalize statements for exact matching by case folding and collapsing whitespace. With the same scope keys, normalized statement, and applicability, return the existing unarchived ID and state. Changes to provenance or confidence require an explicit update.
- `search QUERY --limit N` accepts optional `--include-provisional`. Match exact case-folded Unicode alphanumeric tokens in statement and applicability. Rank by distinct matches, then latest update and ID. Exclude zero-match rows. With a project ID, report `project_has_entries` for project and in-context task entries across states before query and state filters. Global entries do not count. Keep this distinct from an empty matches list and reveal no out-of-scope entries or project registry information.
- `list --scope SCOPE --limit N` enumerates entries in that scope under the supplied IDs, newest update first, then ID. An optional `--state` includes the specified state, including provisional or archived. Without it, return active entries only. Return `data.entries` and boolean `data.truncated`, which is true when more entries match than the limit allows. Apply scope and state filters before determining truncation. The caller can raise `--limit` and run the same list again to get the complete inventory.
- `get ID` uses the search filters, including optional `--include-provisional`. `--history` enables archived lookup in the same scope. Treat inaccessible and missing entries alike.
- `set ID EXPECTED_REVISION CANDIDATE` updates the same unarchived claim in its existing scope. Set its state to `active` for supported confidence or `provisional` for provisional confidence in the same revision-checked transaction. Reject updates to archived entries and collisions with another visible unarchived entry, returning the existing ID for a collision. Change `verified_at` only after a documented check. A different claim or scope gets a new authorized entry, with the old entry archived if superseded.
- `archive ID EXPECTED_REVISION REASON` records the reason and new revision. Updates and archiving check scope and revision in the same transaction as the write. Keep entry IDs stable and make failures atomic. Use schema version 1 and refuse unsupported store versions. A missing database can be created on `add` when its parent exists and is writable. Reads of a missing store report it as unavailable.

Use the [suite CLI convention](../MAP.md#shared-formats), with `status`, `data`, and `error`. Add duplicates succeed. Revision, busy, and update collisions are conflicts. Unreadable stores or unsupported schema are unavailable. Deletion is owner-authorized maintenance. Archive superseded entries and task entries not promoted at closure.

## End-to-end example

During a staging import, the agent learns that the project’s status endpoint accepts a correlation reference. It checks the runbook and receipt and captures the discovery immediately with the service version and evidence-check date. It uses the configured `BETTER_MEMORY_DB` path. A later successor searches the same project and uses the note to locate the endpoint. The actual receipt establishes whether the new import ran. At task close the agent uses `list --scope task --limit 20` with the project and task IDs. If `truncated` is true, it raises the limit and repeats the list until the inventory is complete.

## Success criteria

- Capture during work, then retrieve with qualifiers and provenance. `job` matches `job,` and not `jobs`. Distinguish a scoped project with no entries from a query with no matches. Test truncated and complete task inventories, including that another scope or state cannot affect `truncated`.
- Test the path override, explicit provisional and historical access, add and update duplicates, checked timestamps, stale revisions, and interrupted writes. Test promotion to active, demotion to provisional, and rejection of an archived update. Compare useful reuse and retrieval overhead with existing project sources alone.
- A fresh agent can use the returned note to locate its source and decide whether it applies under the current version. A returned note never appears as proof of execution progress or as a new policy directive.

## Owner decisions

- **Which entries may be global?** Recommend narrow scope by default and explicit permission for reusable personal preferences or cross-project material whose sources can be shared.
- **When should entries be deleted?** Recommend explicit, owner-authorized maintenance after archival. Keep automatic retention outside the first build.
