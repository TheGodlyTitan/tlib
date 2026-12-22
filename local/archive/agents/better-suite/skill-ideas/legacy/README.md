# Python SDK skills

Each folder is a standalone skill. Follow the link to read its workflow and verification cases. Choose the skill for the behavior that needs to change. The examples assume a typed async client backed by SQLite. Check the target implementation for its exact policies.

| Skill | What it does | Problem it solves |
| --- | --- | --- |
| [Wire an SDK resource](wire-sdk-resource/SKILL.md) | Expose an endpoint through typed client namespaces. | An endpoint can work through one client while another advertises unsupported operations or returns the wrong type. |
| [Map an API model](map-api-model/SKILL.md) | Translate wire payloads into typed Pydantic models. | A permissive default can hide missing data, while a strict enum can reject an entire page after a new value appears. |
| [Extend a search operator](extend-search-operator/SKILL.md) | Align typed filters, remote search and SQLite queries. | A filter can silently return different records depending on which backend answers. |
| [Trace cache replay](trace-cache-replay/SKILL.md) | Diagnose entity hits, response replay and offline misses. | An entity miss can still replay stored bytes, and a refresh can accidentally reuse an old response. |
| [Verify stream coverage](verify-stream-coverage/SKILL.md) | Check lazy pagination, early exits and collection coverage. | Stopping early or finishing a filtered search can incorrectly mark an entire collection as cached. |
| [Add a cache include](add-cache-include/SKILL.md) | Carry optional response data through storage and reads. | A partial cached row can suppress a needed request, or a valid empty result can trigger repeated fetches. |
| [Migrate a SQLite schema](migrate-sqlite-schema/SKILL.md) | Keep fresh installs and versioned SQLite upgrades aligned. | Editing only the bootstrap schema leaves existing databases on an incompatible layout. |
| [Test HTTP retries](test-http-retries/SKILL.md) | Verify retry budgets, delays and typed HTTP failures. | A broad retry rule can repeat billable calls or turn a permanent failure into a long wait. |

## Choosing between related skills

- If a repeated read calls the API, start with **Trace cache replay**. If it happens only when requesting optional data, use **Add a cache include**. If it happens only after syncing a collection, use **Verify stream coverage**.
- For a new response field, start with **Map an API model**. Use **Extend a search operator** when the comparison itself changes. A field stored inside existing JSON may need no schema change.
- For one logical request sent several times, use **Test HTTP retries**. Count transport attempts separately from page requests and account lookups.
