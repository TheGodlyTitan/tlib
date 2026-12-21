---
name: extend-search-operator
description: Implement or debug a search predicate spanning a typed query tree, Lucene-style API syntax, SQLite JSON expressions and source selection.
---

# Extend a search operator

Write a truth table for the new comparison before rendering it. Include a matching row, a nonmatch, missing and null fields, and an empty array for list paths. Decide which operands and field shapes are legal.

1. Trace a sibling term from public constructor and exports to the operator enum, field resolver and typed keyword declarations. Reject invalid arity, null operands and incompatible vocabularies when building the query, before any I/O.
2. Inspect both renderers. For remote syntax, reuse quoting and grouping helpers and distinguish exact matches from free text. For SQL, derive paths from resolved fields, bind values in traversal order and reuse casts and array traversal. For literal substring matches, escape SQL wildcards independently of parameter binding.
3. Classify backend support separately from semantic equivalence. A local-only term needs an explicit routing rule and a clear outcome for forced remote use. For dual-backend terms, allow automatic substitution only with evidence that both ask the same question. Enum equality may be exact even when a plain string uses loose matching.
4. If the term bounds a parent collection, derive scope only from a guaranteed bound. Intersect bounds under AND. An unrelated clause leaves an existing bound intact. Keep unknown scope distinct from a proven empty intersection.

## Verify

Use a literal such as `50%_off` alongside `50XXoff`, mixed case, non-ASCII text and a quote. Assert remote syntax against the expected contract and execute SQL on fixture rows, comparing IDs. Include a compound predicate to catch binding order. Check automatic, forced local, forced remote and offline behavior with a fake transport. A mock that simply returns the expected IDs cannot establish remote equivalence.
