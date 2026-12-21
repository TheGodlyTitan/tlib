# Backlog

Improvements found and not yet made. Bugs and open questions are in the
[issue log](issues.md).

| ID | Source | Description | Affects | Priority | Depends on | Phase | Status |
|---|---|---|---|---|---|---|---|
| B-01 | Minecraft | Generate the blocking tree with `endpoint.twin` | Example | Low | none | Next Minecraft change | Open |
| B-03 | PokéAPI | Typed references that know their target model | `client` | Deferred | A second linked API | Unscheduled | Deferred |
| B-04 | GitHub | Infer a page walk's type from its operation | `pagination`, `operations` | Medium | none | After release | Open |
| B-05 | Open-Meteo | Marker defaults for a whole operation | `binding` | Low | A second comma-list API | Unscheduled | Deferred |
| B-06 | NWS | Select a model by requested format | `operations` | Deferred | A second such API | Unscheduled | Deferred |
| B-07 | FRED | Decode error bodies through the client's codecs | `errors`, `pipeline` | Medium | none | Before release if cheap | Open |
| B-08 | Stripe | Read a date-form `Retry-After` | `response` | Low | none | After release | Open |
| B-10 | Congress.gov | Run the Congress, FRED and Stripe clients live | Examples | Medium | Owner supplies keys | Does not block release | Blocked |
| B-11 | Scrydex | Move the credit cap onto `on_request` | `examples/scrydex` | Low | none | Next Scrydex change | Open |

## Done

| ID | Source | Description | Finished |
|---|---|---|---|
| B-02 | JSONPlaceholder | Honour annotations by default, instead of returning dictionaries | 2026-12-21 |
| B-09 | HTTPBin | Case-insensitive response headers | 2026-12-21 |
| B-12 | Decision 2 | Key cache entries by credential, and escape parameters in the key | 2026-12-21 |
| B-13 | Decision 3 | Compare `media_type=` without its parameters | 2026-12-21 |
| B-14 | Decision 5 | Reject `path_params` that contradict a mount in `request()` | 2026-12-21 |
| B-15 | Decision 6 | Report a malformed Pydantic `Json` field as a validation error | 2026-12-21 |
| B-16 | Decision 8 | Test the oldest supported versions in CI | 2026-12-21 |

## Rejected

| Proposal | Why |
|---|---|
| Move Congress.gov to msgspec | Pydantic works there, and FRED and Stripe already exercise msgspec |
| A middleware chain | Each use now has its own place: policy, cache, auth or hook |
| A pagination strategy class per scheme | The schemes differ in two expressions |
| Retries on by default | An SDK author should choose to repeat traffic |
| Follow redirects on by default | It changes a security-sensitive default |
