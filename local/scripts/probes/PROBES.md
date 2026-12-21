# Probe runbook

How to run the API probes correctly, and what has to be true before each
one. The questions they answer, and what the answers change, are in
[../docs/reference/usage.md](../docs/reference/usage.md). Raw evidence for
each run is in `probe_results/`.

| Probe | State | Credits |
|---|---|---|
| Failed requests | answered 2026-11-11 | 6 spent |
| Capped response | answered 2026-11-11 | 1 spent |
| Collection page cost | answered 2026-11-12 | 2 spent |
| Capped rejection cost | answered 2026-11-12 | 0 spent |
| Listing sort | **unrun** | 7 to spend |
| Card search `q` | answered 2026-11-28 | 8 spent |

## The quiet window

Usage data "may be delayed by 30 minutes or more", so credit consumption is
measured as a delta between two readings far enough apart for the endpoint
to have caught up.

That cuts both ways, and the half that is easy to forget is the first one:

```text
    ──── quiet ────┬──── arm ────┬──── quiet ────┬──── read ────
       before      │  requests   │     after     │    delta
                   │             │
     a request made here is NOT in the baseline,
     but it IS in the read ─────────────────────────► inflates the delta
```

**How long to wait.** Measured 2026-11-11, the endpoint had caught up fully
within under eight minutes, and the dashboard sooner. So `--lag 10` is
normally enough:

```bash
python scripts/probe_failed_requests.py read --lag 10
```

Check the dashboard before reading early. If the delta comes back short of
what you sent, wait and read again: a read does not consume the state file,
so re-reading is free and repeatable.

## Shared prerequisites

**1 · Environment.** `.env` at the repository root with `SCRYDEX_API_KEY`
and `SCRYDEX_TEAM_ID`. `httpx` and `python-dotenv` installed. The probes do
not import `src/`, so the SDK does not need to work.

**2 · Working directory.** Run from the repository root, so the scripts can
find `probe_lib.py`.

**3 · A quiet account.** Nothing else may use these credentials during a
probe window: no other script, no second machine, no scheduled job. The
probes cannot detect this, and it is the likeliest way to get a wrong
answer.

`scripts/usage_check.py` is safe at any time — the usage endpoint is free.
`__main__.py` is not: it fetches a card and spends a credit.

**4 · Credit headroom.** A few dozen credits. `python scripts/usage_check.py`.

**5 · Room before the period boundary.** The consumption counter is
period-relative, so a probe armed before the reset and read after it is
void. The read phases detect this and abort, but the spend is still wasted.
`period_end` is in the usage output; leave a few hours of margin.

## Probe 1 · Do failed requests cost credits?

**Answered 2026-11-11: yes, every request bills one credit, failures
included.** Six requests produced a delta of six.

The run also produced two findings it was not looking for:

- Three of the six unexpectedly returned 200. `page=not-a-number` was
  ignored rather than rejected, and the API served a full page of 100
  records at full cost. Those three returning 100 records each, inside a
  delta of six, **rules out per-result pricing** — it would have billed
  three hundred.
- The usage endpoint caught up in under eight minutes, not thirty.

The script now points its second batch at an unknown path, which does
return 404, and its read phase decodes against requests *sent* rather than
requests failed. Re-running is unnecessary; if you do, it costs 6 again.

**Still open:** 5xx and timeouts. Neither can be provoked on demand, so
they stay assumed-billed, consistent with the 4xx result.

## Probe 2 · Does a collection page cost more than one credit?

**Answered 2026-11-12: one credit per page, whatever the page holds.**
Requests returning 1 and 25 records produced a delta of 2.

Per-result pricing was already ruled out by probe 1, so this closed the
cost half of the page-size question. A sweep should therefore ask for the
largest page the API allows, because every page bills the same.

Re-running is unnecessary; if you do, it costs 2 again.

### The maximum page size: 100, from the documentation

The run used the default `--size 25` and received exactly 25, so it only
ever proved the `page_size` parameter is honoured — it never approached the
cap, and the suggestion to ask for 250 while the credentials were in hand
was not taken.

It turned out not to need a request at all. The API documentation states
that the highest allowable `page_size` is 100, which is also the default.
Recorded 2026-11-12 as documentation rather than measurement, in the
Answered table of
[../docs/reference/usage.md](../docs/reference/usage.md#research).

So the Pokémon sweep is fixed at 481 requests for 48,054 cards, and there is
no larger page to ask for. The `--size 250` idea in earlier drafts of this
runbook would have been silently capped to 100 and taught nothing.

**Worth knowing for the transport:** a `page_size` above 100 is not
rejected, it is quietly reduced. With invalid parameters also ignored rather
than refused (probe 1), that is the second case of the API accepting a
request it did not honour, and the second reason the SDK validates
pagination arguments itself before sending.

## Probe 3 · What does a capped request return?

**Answered 2026-11-11.** A capped request returns:

```http
HTTP/1.1 403 Forbidden
{"error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"}}
```

So the transport matches `error.code == "CREDIT_CAP_HIT"`, never the status
alone, since 403 also means ordinary authorisation failure.

Two further findings:

- **The cap does not block `GET /account/v1/usage`.** Usage stays readable
  while everything else is refused, which simplifies probe 4.
- **The `error` field is polymorphic.** This 403 returns an object with
  `message` and `code`; a 404 returns a bare string. The transport parses
  both.

## Probe 4 · Does a capped rejection consume a credit?

**Answered 2026-11-12: no. Capped rejections are free.** Three refusals
under an active cap produced a delta of zero, measured across a 15-minute
window.

This is the only measured case of a non-200 the API does not bill, and it
contradicts what probe 1 made everyone expect. Probe 1 established that
4xx failures are not refunded, and the reasonable guess was that a 403 from
the cap would be billed the same way. It is not.

So repeated attempts after the first `CreditCapError` are harmless rather
than expensive. The SDK still stops after the first one, because the cap
will not clear on its own and the requests cannot succeed — but that is now
a correctness argument about not sending pointless traffic, not a cost
argument. Recorded in
[../docs/reference/usage.md](../docs/reference/usage.md#creditcaperror).

Re-running is unnecessary, and would be free if the cap were set.

**Cleanup, still owed unless it was done at the time:** clear the cap on
the website. Blank means no cap. A cap left set will refuse the next
capture run, which is a confusing failure to debug weeks later.

Checking costs nothing on the website and is the only free way to check:
the usage endpoint stays readable under the cap (probe 3), so
`usage_check.py` cannot tell you. The alternative is one card request — free
if the cap is still live, 1 credit if it is not — which answers the question
by whether it is refused:

```bash
cd scripts && python -c "
import asyncio, probe_lib as lib
async def main():
    async with lib.client() as http:
        r = await http.get('/pokemon/v1/cards/sv1-1')
        print(r.status_code, r.text[:80])
asyncio.run(main())
"
```

A `403` carrying `CREDIT_CAP_HIT` means the cap is still set. A `200` means
it is clear, and cost a credit to find out.

## Recording the answers

Each probe writes `probe_results/<name>.json`: the baseline, every raw
response, the delta and the verdict.

When a probe settles its question, move the answer into the Answered table
in [../docs/reference/usage.md](../docs/reference/usage.md) with the date,
and leave the result file as the evidence. Anything a probe could not
settle stays in the Open table with its default, rather than being quietly
assumed.

A probe that answers something it was not asked — as probe 1 did, twice —
is the normal case rather than a surprise. Record those too; they are the
cheapest findings in the project, since they come free with a spend already
made.
