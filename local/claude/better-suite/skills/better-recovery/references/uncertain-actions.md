# Uncertain actions

For an action that may have taken effect, or sources that disagree about it.

## What settles an outcome

The system that performed the action is authoritative: its job record, receipt,
ledger or stored state, looked up by an identifier tied to this attempt.

| Evidence | Settles it? |
|---|---|
| A completed job with this attempt's correlation ID | Yes, `applied` |
| The service states it rejected or never accepted this request | Yes, `unapplied` |
| A lookup finds nothing, and the record is complete and current | Usually `unapplied`. Confirm the request cannot still be queued. |
| A lookup finds nothing, and the record may lag | No |
| A timeout, a dropped connection, or a log line saying "submitting" | No |
| A similar job without a matching identifier | No. It may belong to someone else. |
| A memory note or the old run's summary | No. It can only point to a lookup. |

## Retrying an unknown

Stay blocked unless both hold:

1. The retry is authorized.
2. The service guarantees idempotency for this exact action and key, and the key
   is still within its validity period. A similar endpoint's guarantee does not
   count.

Then, before sending it, save a new `unknown` operation with `prior_attempt_id`
naming the earlier one and `idempotency_ref` citing the guarantee.

## After a retry

Settle each attempt on its own evidence. A receipt can prove the intended
effect happened while leaving the first attempt unexplained. Keep that attempt
`unknown` and ask the owner for a disposition before closing. Do not mark it
`applied` by inference.

## When no lookup exists

Return a blocker that names the action, what is known, the risk of repeating
it, and who could find out. Continue unrelated work the plan permits.
