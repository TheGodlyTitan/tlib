---
title: tlib proposals are numbered per project and their status lives only in metadata
author: DevTommy
date: 2026-12-23
branch: endpoint-restructure
cost: { minutes: 23, tokens: 200739 }
id: l-fff065d8
scope: repo
status: active
src: agent
touches:
  - pyproject.toml
---

## Decided
- Proposal skill is `.agents/skills/tlib-proposals`. Section layout is defined once, in its `assets/full.md` and `assets/short.md`, which `scripts/check_proposal.py` reads, so headings cannot drift from the checker.
- Status changes never move files, because a moved file breaks links and hides where it stands. Old files under `tasks/completed/` stay as they are.
- A project is a top-level folder with a `pyproject.toml`, so the owner's `icollect` counts.

## Tried and ruled out
- Scoring every criterion in the evaluation: in earlier endpoint proposals most rows read meets to meets and changed no decision. Only changed verdicts are tabled.
- Sending every new public name to the long form: a purely additive change filled it with filler, so additive changes may use the short form.

## Watch out
- A script-clean proposal can still miss callers; in the trial only the independent review caught that.
