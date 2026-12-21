---
name: add-cache-include
description: Add or debug an optional API include whose availability affects feature checks, cached entity eligibility and collection coverage.
---

# Add a cache include

Trace one existing include from public keyword to request, raw payload, stored flag and read predicate. Write down what the caller requested, what the plan allows, what the server actually returned and what the collection can claim. These can differ.

## Define presence before normalization

Use payload fixtures for omitted, null, empty and populated values. For example, an empty report array can prove reports were supplied, while an empty price array proves nothing about a particular price category. Check all variants and distinguish category discriminators. Compute evidence before replacing nested data with empty placeholders.

## Carry the decision through each layer

1. Map the keyword to the feature used by plan checks and update request parameters where needed. Some endpoints always request all includes. Avoid an extra plan request just to annotate coverage.
2. Follow the repository split and reconstruction paths. Preserve parent, variant and category identity. Check whether a newer payload replaces prior evidence or merges it. If a persisted flag is needed, account for fresh and upgraded schemas and what older rows can prove.
3. Apply the same feature predicate to single-row reads, scoped iteration and the live count used for coverage. Multiple requested features must be satisfied together on eligible rows.
4. For completed sweeps, inspect how served features are inferred and accumulated. Keep collection flags separate from individual row evidence. Follow explicit stale marking and invalidation through the next read.

## Verify

Seed two rows, one with only feature A and one with only B. A request for both should find zero eligible rows even if the scope records both flags. Replace one row with a payload carrying both, reopen storage and assert one eligible row with correctly reconstructed values. Check empty-but-present data, a later leaner payload and a denied request with a counting transport.
