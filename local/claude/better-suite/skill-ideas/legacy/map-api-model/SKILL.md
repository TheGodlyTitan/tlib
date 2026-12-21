---
name: map-api-model
description: Add or repair Pydantic response fields, nested models and enum vocabularies when wire payloads differ across domains or evolve over time.
---

# Map an API model

Collect a minimal raw payload and a sibling model. Identify fields supplied by the server, fields added during response stamping and fields reconstructed by storage. Validate at the same boundary as the caller.

## Choose ownership

- A top-level record can carry both a domain marker and an entity kind. A nested value may need only the domain marker. Follow the hierarchy tests and sibling base order.
- Reuse a shared generic when the structure has the same meaning across domains. Bind its domain parameter at the point of use. Compare translation and summary payloads separately before sharing required fields.
- Keep a domain vocabulary local unless both the values and their meanings are shared. Use the existing tolerant enum base for open response vocabularies. Check write and filter validation independently.

## Map differences deliberately

Build cases for an omitted key, explicit null, empty container and populated value. A required nullable field accepts null but still requires the key. A default makes omission legal. Use the existing null-to-empty or scalar-to-list alias only for fields whose wire contract allows that conversion. Preserve distinctions used by cache eligibility before normalization.

For example, a tags field accepting a single string, a list or null should yield one item, the original sequence or an empty list. Test an omitted key separately and reject a malformed object. Avoid a global validator that changes unrelated list fields.

## Verify the boundary

Exercise a known enum, a future string and a wrong-shaped value through the owning model. Check the serialized value survives a JSON round trip and the malformed shape follows the existing validation policy. For persisted records, compare the stamped response and repository read, including nested timestamps. Update public exports and typed filter parameters only where the field is exposed.
