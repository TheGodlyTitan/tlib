---
title: "Endpoint client maps merge down subclasses, and error rules still take one response"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 3, tokens: 53965 }
id: l-a07d795d
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/clients/base.py
---

## Decided
- A client subclass's headers, query parameters and codecs add to its parent's, as its error map already did. One rule for all four, settled before 0.1.0 because changing it later would break clients. In the code: `merge_declared` in `endpoint/src/endpoint/clients/base.py`.
- An error rule still receives one response, which now carries the decoded body. In the code: `Response.error_body`, attached by `with_decoder` in `endpoint/src/endpoint/engine/failures.py`.
- Checking every declaration is a test helper, not part of building a client, so building stays cheap. In the code: `check_operations`.
- Minecraft keeps declaring inherited path parameters, as the example whose calls need no `bind`.
## Tried and ruled out
- Passing the decoded body to a rule as a second argument. It would change every existing rule.
- Merge helpers as client methods. A namespace of the same name would hide them.
## Watch out
- The retry policy also asks an error rule for its answer, by a separate path. Both need the decoded body, or an error is raised as one kind and retried as another. In the code: `open_attempts`, `status_failure`.
- A rejected stream's body is unread when the retry policy asks, so a rule reading the body cannot make a stream retry.
