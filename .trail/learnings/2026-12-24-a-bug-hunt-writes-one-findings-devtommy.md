---
title: A bug hunt writes one findings file that bug-fix both reads and updates
author: DevTommy
date: 2026-12-24
branch: endpoint-restructure
cost: { minutes: 1, tokens: 2433 }
id: l-567a8777
scope: repo
status: active
src: agent
---

## Decided
- `findings.md` is the only hand-off between the bug-hunt and bug-fix skills, and also the record of what was fixed. In the code: `.agents/skills/bug-hunt/scripts/findings.py` is the only writer of it after combining.
- The hunt proves each problem and describes the fix; bug-fix builds and tests it. Building tested patches in the hunt meant every fix was tested twice.
- Findings that share a file are fixed in order, all others at the same time, so parallel agents never edit one file.

## Tried and ruled out
- Separate reports, patches, a status file and a fixes tracker: four places that could disagree, needing scripts only to compare them.
- Hunting areas one after another: areas are independent, so verification starts as each one is hunted.

## Watch out
- Hunt 001 for endpoint uses the older format, so bug-fix cannot read it as it is.
- Neither skill has been run on real code with agents yet. Only the scripts and git steps were tested.
