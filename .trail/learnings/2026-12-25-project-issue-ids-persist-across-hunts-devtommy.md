---
title: Project issue IDs persist across hunts and discoveries
author: DevTommy
date: 2026-12-25
branch: endpoint-002/fixes
id: l-d3205e7d
scope: repo
status: active
replaces: l-06f1307f
src: agent
touches:
  - ".agents/skills/bug-hunt/scripts/issues.py"
  - ".agents/skills/bug-hunt/references/registry.md"
  - ".agents/skills/bug-fix/references/project-fix.md"
---

## Decided
The coordinator allocates TYPE-NNNN with add in .agents/skills/bug-hunt/scripts/issues.py. Each type has one sequence per project. Hunters work independently. A fixer or checker who proves a new problem submits a separate draft linked to the originating ID. An independent verifier checks it. The owner controls expansion of a captured fix selection.

## Tried and ruled out
Restarting issue IDs per hunt made adapters.generics-03 refer to different causes in Endpoint hunts 001 and 002. Match scope, cause and evidence. Keep namespaced aliases and preserve independent submissions as linked duplicates.

## Watch out
Record every proved issue, including low severity. Keep imported suspicions with a source and recheck condition in the hunt. Preserve declined history as deferred. Reject wrong or intended claims with evidence. Get owner approval of the hunt plan before dispatch.
