# Notes — project settings and permissions

## Source ideas

- `agent-vs-skills.md` §When to Create a Specialized Agent → "Permission
  Isolation — Restrict agents to specific tools, files or operations." The
  document reaches for permissions and concludes an *agent* is the mechanism.
  It is not: `settings.json` is, and it costs one file instead of one agent per
  restriction.
- `branch-workflow.md` §5 → "Leave remote publication to the Owner unless
  explicitly authorized." An authority boundary stated as prose with no
  enforcement.
- `memory-management.md` → "Do not store secrets, credentials or sensitive
  execution data."
- Task brief §Phase 3 → "Security and permissions", "Owner interaction and
  approval boundaries".

## Evidence gathered

```
$ ls .claude/
CLAUDE.md  memory  skills            ← no settings.json, no settings.local.json

$ cat ~/.claude/settings.json | head -4
{ "permissions": { "defaultMode": "auto" },      ← every tool auto-approved

$ ls -la | grep -E 'scrydex.db|\.env'
-rw-r--r-- 1 albie 197609        185 Nov 24 16:36 .env
-rw-r--r-- 1 albie 197609 1715326976 Dec  4 19:28 scrydex.db     ← 1.7 GB
```

`pyproject.toml` markers:

```
"integration: calls the live Scrydex API, costs money, needs credentials",
"credits(n): the credits one integration test declares it spends. The ledger
 fails the test if more were sent, and --credits N refuses the session at
 collection if the declarations exceed N."
```

`.github/workflows/ci.yml` header, 20 lines of commentary on why CI holds no
credentials, ending: *"A run that spends credits is made by hand, by the
maintainer, and is forbidden in a check rather than deferred."*

## The gap in one sentence

CI cannot spend credits by construction; a local agent in auto mode can spend
them with a single `pytest tests/integration`, and nothing anywhere would stop
it or ask first.

## Observations

- The `credits(n)` marker and `--credits N` guard are a *budget* mechanism, not
  an *authorization* mechanism. They cap how much a sanctioned run spends. They
  do not decide whether the run was sanctioned.
- `.gitignore` protects commits. It does not protect reads (`.env` → API key
  into context) or writes (`scrydex.db` → a 1.7 GB file an agent could truncate
  while "cleaning up").
- No hook can be registered without this file existing, so two other proposals
  (`standards-enforcement-automation`, `infrastructure-integrity-checks`)
  depend on it for their hook half.
- `settings.local.json` is the correct home for anything machine-specific
  (interpreter path), and it must be gitignored; `settings.json` is committed.

## Rejected while drafting

- **An agent with restricted tools** (the `agent-vs-skills.md` suggestion). A
  deny rule is one line and applies to every executor including the primary
  agent. An agent definition applies only to work routed through it.
- **A pre-commit hook blocking `.env`.** `.gitignore` already covers the commit
  path; the exposure is reading it into context, which a permission rule covers
  and a commit hook does not.
- **`defaultMode` override at project level.** Changing the owner's chosen auto
  mode for one repository is a workflow preference, not a safety fix. The deny
  rules work under auto mode. Flagged as an Owner decision instead.
