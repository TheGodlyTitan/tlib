---
title: A re-read that finds a collection incomplete must withdraw the record that says it is held whole
author: DevTommy
date: 2026-12-26
branch: main
cost: { minutes: 51, tokens: 283585 }
id: l-df5a1074
scope: repo
status: active
src: agent
touches:
  - scrydex-rewrite/src/scrydex/fetch/page_walk.py
---

## Decided
- When a walk ends without every record held, it deletes the row that says the collection is held whole, unless a later reading wrote that row. Otherwise the old row keeps answering: searches gave 150 of 151 cards for free with `complete=True`, and never recovered.
- An older reading never replaces the dates of a later one, because a slow read that ends after a sync would make `max_age` buy everything again.

## Tried and ruled out
- Only skipping the write when a walk is incomplete: right for a first reading, but it leaves an earlier claim standing. Every test began with nothing held, so none noticed.
- Writing the new total instead of deleting: rows of records that have since gone can make up the number.

## Watch out
- Test completeness from a collection that was already held whole, not only from an empty database.
- Check that a guard-removal run passes with nothing removed. A relative temporary folder made every test fail, which looked like every removal being noticed.

In the code: scrydex-rewrite/src/scrydex/fetch/page_walk.py (`_finish`, `_forget_coverage`), storage/repositories/coverage_repository.py (`forget`, `keep_newer`); tests/unit/resources/test_paid_answers.py
