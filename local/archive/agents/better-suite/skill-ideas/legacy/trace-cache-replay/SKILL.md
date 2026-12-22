---
name: trace-cache-replay
description: Debug unexpected API calls, stale results or offline failures in a Python client with both entity storage and a raw HTTP response cache.
---

# Trace cache replay

Reproduce with one ID, a fixed clock, temporary storage and a counting fake transport. Give the entity, stored body and network response distinguishable values. Separate plan lookups from resource requests.

## Trace in lookup order

1. Check whether the public method asks for a stored entity, allows response replay or forces a request. Inspect the repository predicate, including feature flags. The endpoint TTL may never run on an entity hit.
2. For replay, compare the exact path and canonical query on write and read. Reordered parameters should share a key. Page, language, filters and includes that change the response must remain distinguishable. Use the same encoder on both paths.
3. Check the stored acquisition time against the replay TTL. Exercise just below, at and above the boundary, plus disabled expiration. Preserve the original timestamp on replay so repeated reads cannot extend freshness.
4. Follow the offline branch before network setup. Check a missing ID separately from a collection miss and an explicit refresh. Preserve the established error for each.
5. On a network miss, trace plan checks, response commit, stamping, validation and entity persistence. A raw response committed independently should survive a later validation failure. Check the single-record write order separately from bulk ingestion.

## Prove the fix

Seed only the raw body, read twice and inspect both return values and request counts. Repeat with an expired body and with replay explicitly bypassed. Inject a malformed record and inspect both storage layers after failure. Report which lookup decided the result and how many resource requests each case made.
