---
name: test-http-retries
description: Change or test an async HTTP client's retry policy, rate-limit handling, quota state or mapping of status codes to SDK exceptions.
---

# Test HTTP retries

Find the retryable status set, transport exception boundary, delay parser, retry ceiling and client-level state. Derive expected behavior from the existing policy and the requested change. Keep retries at one layer so outer resource calls do not multiply the budget.

## Build a deterministic test

Use a scripted fake transport. Record each path and parameter set. Replace sleep where the loop looks it up, freeze the clock for HTTP dates and control jitter. Make an unexpected extra request fail immediately.

| Sequence | Check |
| --- | --- |
| Success on first attempt | One call and no sleep |
| Transport failure then success | Same request repeated after one bounded delay |
| Repeated retryable failures | Initial attempt plus allowed retries, no sleep after exhaustion, final error preserved |
| Rate limit then success | Numeric and HTTP-date delays, including zero and past dates |
| Invalid or excessive delay | Fallback for malformed input and the policy's stop condition above the ceiling |
| Nonretryable status | One call and the correct public exception, including status or reason where exposed |

Test a zero retry budget separately. If only rate limits are retryable HTTP responses, include a server failure to catch accidental widening. Exercise structured error bodies and plain text.

## Check state across calls

Where a quota error is remembered, distinguish it from ordinary access denial with the same status. Trigger the cap, attempt another resource call and verify the transport count stays fixed. Exercise any allowed usage lookup and a separate client. Cancel during a simulated wait and verify cancellation propagates without another send.
