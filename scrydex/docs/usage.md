# Usage and overage protection

The Scrydex API is credit-based. Each plan includes a monthly allowance, and
requests past it bill as overage.

There are two ceilings available, and they are not alternatives. The
account-level credit cap in the Scrydex dashboard is the hard one, and the
SDK is the early one. Credit enforcement is part of the shared runtime,
enabled by default, and ships in v1.0 (D-7 in the
[specification](../SPEC.md)).

Three separate capabilities live here:

- **The account cap** — recommending and respecting the server-side limit.
- **Enforcement** — refusing requests that would exceed the local budget.
- **Tracking** — reporting where a caller's requests went.

Enforcement protects money. Tracking answers questions. They share a
counter and nothing else.

## The account credit cap

Scrydex accounts have a credit cap, set on the website. Per the
documentation: *"Leave blank for no cap (standard plan limits and overages
will apply)."*

That is the strongest protection available, and the SDK should say so
rather than compete with it:

- It is enforced by Scrydex, so it covers every process, every application
  and every other SDK instance using the credentials.
- It survives a crashed process, a forgotten script and a second machine.
- It cannot be miscounted, because it is not a count the SDK maintains.

So the first line of the usage documentation should be: **set a cap on your
account.** Nothing the SDK does is a substitute for it.

### Then why enforce locally

Because the cap is blank by default, and because it is coarse. It is a
single number with no view of what spent it:

| | Account cap | SDK enforcement |
|---|---|---|
| Scope | The whole account | One client, one process |
| Set by | A person, on the website | Configuration, per client |
| Default | Blank, no cap | On |
| Granularity | One account total | Per plan, per budget, per resource |
| When it stops you | On the request, as an API rejection | Before the request, locally |
| Costs a credit to find out | Unknown, see the open questions | No |
| Attribution | None | Which game, resource and endpoint |

The two work together, and the recommended arrangement is to set
`max_credits` at or just below the account cap. The SDK then stops first,
with a named local exception naming what was about to be spent, rather than
the caller discovering the cap through an API rejection mid-run.

## The problem

Even with a cap set, these are unsolved:

- Nothing attributes spend. A cap stops everything at once and says nothing
  about which resource consumed the month.
- Concurrent requests each see the same remaining balance and all proceed,
  spending credits the account does not have.
- A sweep discovers the ceiling by hitting it, halfway through, rather than
  being told before it starts that it does not fit.
- Every developer writes their own tracking and blocking logic.
- An account with no cap set — the default — has no protection at all.

## Plans

Four plans, recorded 2026-11-10. There is no free tier.

| Plan | Included credits | Overage per credit |
|---|---|---|
| `Plan.STARTER` | 5,000 | $0.006 |
| `Plan.GROWTH` | 50,000 | $0.002 |
| `Plan.PROFESSIONAL` | 250,000 | $0.0016 |
| `Plan.ENTERPRISE` | 1,000,000+ | negotiated |

```python
from scrydex import Plan, Scrydex

client = Scrydex(api_key, team_id)              # the plan is derived
client = Scrydex(api_key, team_id, plan=Plan.STARTER)   # or overridden

print(Plan.STARTER.monthly_credits)      # 5000
print(Plan.STARTER.overage_rate)         # 0.006
print(Plan.GROWTH.has(Feature.VISION))   # True
```

The SDK derives the plan rather than asking for it (D-11).
`total_credits_consumed + credits_remaining` from the usage endpoint is the
plan allowance, and the allowance identifies the plan — which is what makes
gating and overage accounting possible without a caller supplying something
they may get wrong. The `plan` argument stays as an override, and whichever
way it is arrived at, it belongs to client configuration so that every
resource and game measures against the same allowance.

`Plan.ENTERPRISE` is a custom contract: its allowance is above a million and
its overage terms are not published. It therefore requires `max_credits` to
be given explicitly, and the SDK treats that as the allowance rather than
guessing at one.

These values are maintained in the SDK and will drift when Scrydex changes
them. That is a known maintenance cost, and the mitigation is the same
derivation D-11 relies on: the allowance comes from the usage endpoint at
sync time, below, and the table is what turns it back into a plan name.

### Feature gating

Plans differ in what they can reach, not only in how much. This matters more
than the credit count, because a request to a locked endpoint is a request
that cannot succeed.

| Feature | Starter | Growth | Professional | Enterprise |
|---|---|---|---|---|
| All games | yes | yes | yes | yes |
| Raw prices | yes | yes | yes | yes |
| Graded prices | — | yes | yes | yes |
| Population reports | — | yes | yes | yes |
| Price trends | — | yes | yes | yes |
| Price history | — | yes | yes | yes |
| Vision: image analysis | — | yes | yes | yes |

So the SDK refuses a locked call locally, before it reaches the network:

```python
from scrydex.errors import PlanAccessError

client = Scrydex(api_key, team_id, plan=Plan.STARTER)

try:
    history = await client.pokemon.price_history.fetch("sv1-1")
except PlanAccessError as exc:
    print(exc.feature)          # Feature.PRICE_HISTORY
    print(exc.required_plan)    # Plan.GROWTH
```

- A locked request is never sent. Whether Scrydex bills a rejected request
  is unknown, and the cheapest way to not find out is to not send it.
- The error names the feature and the lowest plan that includes it. A caller
  should not have to read a pricing page to understand a failure.
- Gating is declared per resource, beside the path and the cache tier, so a
  new resource states what it needs:
  ```python
  class PokemonPriceHistoryResource(PriceHistoryResource[PriceHistory]):
      path = "pokemon/v1/cards/{id}/price_history"
      requires = Feature.PRICE_HISTORY
      credits = 3
  ```
  Neither the resource nor a `PriceHistory` model exists: the sketch shows
  the declaration, and the model arrives with the resource, written against
  a captured payload. See [models.md](models.md#where-a-model-lives).
- There is no unknown plan to serve. The plan is read when the client
  starts, and an allowance matching no tier raises `UnknownPlanError` there
  rather than leaving the gate open: without a plan the SDK cannot tell a
  field the account may not have from one the card does not carry, which is
  the whole reason it derives one. An account on terms the table does not
  recognise states its plan in the configuration.

This has a development consequence worth stating plainly: on Starter, price
history and Vision cannot be developed or captured at all. Both are gated,
so the stages that need them wait for a plan change. See
[timeline.md](timeline.md).

### Custom limits

A caller may want a budget below their plan.

```python
client = Scrydex(api_key, team_id, plan=Plan.GROWTH, max_credits=5000)
```

The effective limit is the lower of the plan allowance and `max_credits`. A
custom limit can never raise the plan allowance.

## Credit costs

A request is not one credit. Known costs, recorded 2026-11-10:

| Request | Credits |
|---|---|
| Card, expansion, sealed product, listing | 1 |
| Price history | 3 |
| Vision image analysis | 5 |
| `GET /account/v1/usage` | 0 |

Cost is per request, not per result: three requests returning a hundred
records each cost three credits, measured 2026-11-11. A request that
**fails does not bill** — recorded 2026-11-28, and see the note under
[Do failed requests bill?](#answered) for what the probe actually showed.

Consequences for the limiter, all of them load-bearing:

- **A reservation is for the endpoint cost, not for one credit.** Reserving
  one and spending five is how an account goes over while the SDK reports
  itself within budget.
- **A failed request is released, not reconciled as spent.** A failure
  bills nothing, so holding its reservation would report an account as
  closer to its limit than it is.
- **Cost is declared on the resource**, as `credits` beside the path, so it
  is visible where the request is defined rather than held in a lookup table
  somewhere else.
- **An unknown cost defaults to the highest known cost**, not to one.
  Over-reserving delays a request; under-reserving bills for it.
- **The retry budget is not part of the reservation.** A retry only
  happens after a failure, and a failure bills nothing, so three attempts
  at a price-history call is three credits and not nine. One attempt is
  what the limiter reserves for.
- **Capture runs are priced accordingly.** A price-history sweep costs three
  times a card sweep, which is a planning fact rather than an
  implementation one. See [testing.md](testing.md).

Page size does not affect the cost of a collection request. Measured
2026-11-12, a request returning a single record and one returning 25 cost a
credit each, so a collection page bills once however full it is. Page size
would otherwise decide how many requests a sweep needs, but the documented
maximum of 100 is also the default, so there is no larger page to ask for
and the request count follows directly from the record count.

## Tracking

`UsageTracker` holds the SDK local view of consumption:

| Tracked | Meaning |
|---|---|
| Credits consumed | Known spend this period |
| Credits reserved | Outstanding requests not yet reconciled |
| Available credits | Effective limit minus consumed minus reserved |
| Effective limit | Lower of plan allowance and custom limit |
| Billing period | Period start and end |
| Last sync | When the account endpoint was last read |

Separately, and for the caller rather than the limiter, it records request
statistics:

| Metric | Meaning |
|---|---|
| Total requests | HTTP requests actually sent |
| Requests per game | Spend distribution across games |
| Requests per endpoint | Spend distribution across endpoints |
| Successful requests | 2xx responses |
| Failed requests | Everything else. None of them billed |
| Cache hits | Calls served without a request |
| Cache misses | Calls that needed one |
| Cache hit rate | Hits over eligible calls |
| Response times | Duration distribution |

A cache hit is not a request. Counting it as one makes the hit rate
meaningless and the credit count wrong.

```python
print(client.usage_report())
```

```text
Scrydex Usage Report
─────────────────────────────

Total API Requests:      1,250

Pokémon:
    Cards:                 850
    Expansions:            300
    Listings:              100

Cache:
    Hits:                  900
    Misses:                350

Cache Hit Rate:          72.00%

Credits:
    Consumed:            1,250
    Limit:               5,000
    Remaining:           3,750
```

Tracking is local. The SDK sends no telemetry anywhere.

## Synchronisation

`GET /account/v1/usage` costs no credit, and a recorded response is in
[../json/usage.json](../json/usage.json):

```json
{
  "data": {
    "total_credits_consumed": 2,
    "overage_credits_consumed": 0,
    "credits_remaining": 4998,
    "period_start": "2026-11-07T23:01:58.000Z",
    "period_end": "2026-12-07T23:01:58.000Z",
    "daily_usage": [{"date": "2026-11-07", "credits_consumed": 2}]
  }
}
```

Note the `data` envelope, and that `daily_usage` includes days with zero
consumption.

The SDK synchronises on entering the client context, periodically while it
runs, after a configurable number of requests, and more often as the limit
approaches.

### The lag

The API documentation states that this data "may be delayed by 30 minutes
or more". That single sentence decides most of the enforcement design.

In practice it is much faster. Measured 2026-11-11, the endpoint reflected
six credits of spend within under eight minutes, and the dashboard showed
them sooner. That is worth knowing, and it is not worth designing around:
the documentation promises nothing better than thirty minutes, so the SDK
is built for thirty and is pleasantly surprised. A probe, which is run by a
person watching the result, can use the shorter window.

The endpoint is authoritative about the past and silent about the present.
So:

- **Local tracking is the authority inside the lag window**, not a
  convenience. Every request the SDK makes is counted locally the moment it
  is made, and that count is what the limiter reads.
- **A sync can only raise the known-consumed figure, never lower it.** A
  server figure that is lower than the local count is a stale server
  figure, not evidence that credits came back. Taking the server value
  verbatim would hand back credits that are already spent.
- **The local ledger is persisted**, in the cache database, keyed by
  `period_start`. This is the consequence that is easy to miss: a process
  that restarts and reads a server figure up to thirty minutes stale would
  resume from a count that excludes everything it just spent. A sweep
  interrupted and restarted twice could overshoot an entire allowance that
  way.
- **Periods reset from `period_start`, not from the calendar.** The sample
  runs 7 November to 7 December, so the period is anchored to the account
  rather than to the month. When `period_start` changes, the local ledger
  for the previous period is retired and counting begins at zero.
- **Reconciliation looks for drift, not for truth.** If the server figure
  exceeds the local count by more than outstanding reservations, something
  outside this runtime is spending credits, and that is worth reporting to
  the caller rather than silently absorbing.

### Deriving the allowance

`total_credits_consumed + credits_remaining` was exactly 5,000 in every
reading taken on 10 and 11 November, which is the Starter allowance. The
endpoint therefore implies the plan allowance without being asked, for
free.

Because it is free and because it is a request, the reading doubles as the
credential check, and it is the first thing a client does: entering one
reads the usage endpoint, so a wrong key or team ID is an
`AuthenticationError` at startup rather than a 401 on the first card, and
for free either way. A client never opened as a context manager reads it on
the request path instead, before the first send. Either way it happens
once, and costs nothing.

What it implies is the **plan** allowance, and nothing narrower. Measured
2026-11-11 with the account cap set at 2 and actively refusing requests,
the endpoint still reported 4,998 remaining. So:

- The derived figure is a cross-check on the SDK plan table, not a budget.
  A mismatch means the plan argument is wrong or the table is out of date,
  and is reported rather than ignored.
- The effective limit stays the lower of the plan allowance and
  `max_credits`. A caller who sets an account cap mirrors it in
  `max_credits`, because nothing in the API will tell the SDK the cap
  exists.
- The declared plan remains primary. The identity has not been tested
  against an account in overage, where `credits_remaining` may floor at
  zero.

## Enforcement

Every request passes the usage manager before the transport. There is no
path around it.

```text
1. A resource needs a request, and declares its feature and credit cost.
2. The manager checks the plan for the feature. Locked, and nothing is sent.
3. The manager checks the budget against the cost, including retries.
4. The limiter reserves that many credits, atomically.
5. The transport sends the request.
6. The reservation is reconciled against the outcome.
7. The tracker updates the persisted ledger.
8. Usage synchronises, if it is due.
```

A request that does not fit the budget is blocked before transmission, not
cancelled after.

### Concurrency

Two credits remaining, two concurrent requests, both checking the balance
independently: both see two and both proceed. That is the failure this
design exists to prevent.

Reservations are therefore atomic within the client runtime, and available
credit counts reservations as spent. The implementation must also define
reconciliation for the cases that are not a clean success:

- A failed request. A 404 costs nothing, recorded 2026-11-28, so the
  reservation is released rather than held.
- A timeout, where the request may or may not have reached the API. The
  reservation is held as spent until the next synchronisation corrects it.
  Failing closed is cheaper than failing cheap.
- A response that consumes no credit, such as the usage endpoint itself,
  which is not reserved at all.

### UsageLimitError

```python
from scrydex.errors import UsageLimitError

try:
    card = await client.pokemon.cards.fetch("sv1-1")
except UsageLimitError as exc:
    print(exc.limit, exc.consumed, exc.available)
```

It carries the enforcement decision: the effective limit, known
consumption, outstanding reservations and available credits. A caller who
cannot see why they were blocked will disable the protection.

Overage is opt-in, never implicit:

```python
client = Scrydex(api_key, team_id, plan=Plan.STARTER, allow_overage=True)
```

### CreditCapError

When the account cap stops a request, the API refuses it rather than the
SDK. Measured 2026-11-11, that refusal is:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"}}
```

So the transport matches on `error.code == "CREDIT_CAP_HIT"`, never on the
status, which is also used for ordinary authorisation failures. The cap
does not block `GET /account/v1/usage`, so usage stays readable while
everything else is refused.

That is a different event from `UsageLimitError` and gets a different
exception, under `APIError` because the API answered:

```python
from scrydex.errors import CreditCapError

try:
    card = await client.pokemon.cards.fetch("sv1-1")
except CreditCapError:
    # The account cap is reached. Raise the cap, or wait for the period.
    ...
```

Behaviour:

- The SDK stops after the first one. Every subsequent request on that
  client raises without being sent, because the cap will not clear on its
  own. Measured 2026-11-12, a capped refusal is free, so this is about not
  sending requests that cannot succeed rather than about cost.
- It is never retried, the same way a 401 is never retried.
- The message says what it is. A caller who reads "403 Forbidden" will go
  looking at their API key, which is the wrong half of the account.
- `allow_overage=True` does not affect it. The cap is not the SDK budget,
  and the SDK cannot raise it.

## Architecture

```text
scrydex/usage/
├── manager.py    coordinates synchronisation, enforcement and policy
├── limiter.py    atomic reservations, concurrency safety
├── tracker.py    consumption, reservations, statistics
├── plans.py      Plan and its allowances
└── models.py     UsageInfo, the account endpoint response
```

### Which side calls which

Settled in stage 5, against the code that answers it — roadmap Open
Question 1. The boundary runs between the two things that looked like one:

| | Who | When |
|---|---|---|
| Gate the feature, reserve the credits, reconcile | the **resource** | steps 3 and 6 of [resources.md](resources.md#implementation) |
| Report each attempt that was sent | the **transport** | the Instrumentation row of [http.md](http.md#responsibilities) |

So the earlier sentence here — "the transport calls into the manager" — was
right about the call and wrong about what it is for. The transport does
call into the usage stratum, once per attempt, and what it reports is what
it sent; it never decides whether to send. That decision belongs to the
request path in [SPEC.md](../SPEC.md), where every route to the transport
passes the manager first.

Mechanically: the resource asks the manager for a `Reservation`, hands that
object to `HTTPClient.get(..., reservation=...)`, and reconciles it
afterwards. The transport knows one method on it, `record_attempt`, stated
as a `Protocol` rather than imported — `usage/` sits above `http/`, so the
import may only run the other way.

### What shipped

`src/scrydex/usage/`, in stage 5, as the five modules above.

| Piece | Where |
|---|---|
| The plan table, the feature matrix, D-11's derivation | `plans.py` |
| `UsageInfo`, the `data` envelope, the allowance | `models.py` |
| Counters, statistics, the persisted ledger, the report | `tracker.py` |
| `Reservation` and the one lock | `limiter.py` |
| Synchronisation, gating, the effective limit, failing closed | `manager.py` |

Two policies in this document are implemented more simply than it describes,
deliberately. Synchronisation happens on the first request and then when the
last one is older than `SYNC_INTERVAL`, five minutes, chosen rather than
measured; "after a configurable number of requests" has no configuration
option to hang on, and "more often as the limit approaches" is not
implemented. And a refresh that fails is not the same as a first
synchronisation that fails: the first is a warning and the local ledger
stays in charge, which is what it is for inside the lag window; the second
blocks every request, which is what failing closed means.

## Limitations

Stated here, and in the public README, because a protection that is trusted
beyond its reach is worse than none.

- **Only this runtime.** Other applications, other SDK instances and other
  processes using the same credentials spend credits the SDK cannot see.
  One client per process; several clients in one process do not share a
  limiter.
- **The account endpoint lags**, by up to thirty minutes or more per the
  documentation, though measured at under eight. Inside that window the SDK
  works from its own count, and that count is only as good as the requests
  it saw.
- **SDK enforcement is the weaker of the two ceilings.** The account cap is
  server-side and absolute; this one is per process and depends on its own
  counting being right. Where they disagree, the cap wins, and the SDK
  learns about it from a rejected request.
- **The cap is invisible to the SDK.** Measured 2026-11-11: with the cap
  refusing every request, the usage endpoint still reported 4,998 credits
  remaining. The SDK cannot know whether a cap is set, or what it is, until
  a request comes back refused. A caller who sets one mirrors it in
  `max_credits`; the SDK cannot do it for them.
- **Plan allowances and credit costs live in the SDK.** When Scrydex changes
  them, the SDK is wrong until it is updated. Deriving the allowance from
  the usage endpoint limits the damage; the per-endpoint costs have no such
  cross-check.
- **Multi-process enforcement needs shared state** the SDK does not have.
- **`cache=False` leaves the ledger in memory.** The ledger lives in the
  cache database, and a caller who disables the cache does not get a
  database created behind their back. The count is then good for the life
  of the process only, so a restart resumes from the server figure, which
  may be half an hour stale. A caller who restarts mid-sweep wants the
  cache on.
- **Failure accounting depends on API behaviour** that has not yet been
  confirmed.
- **When usage cannot be synchronised, enforcement fails closed.** Blocking
  a request is recoverable; unverified spending is not.

The SDK cannot guarantee an account never incurs overage. It can guarantee
it never knowingly caused it. The account cap is the thing that can
guarantee it, and the documentation should send callers there first.

## Research

Stage 0 of the [timeline](timeline.md). Each answer is recorded with the
date it was established, because every one of them can change without the
SDK being told.

### Answered

Dated per row, because any of them can change without the SDK being told.
Every row naming a probe is measured, and that probe's result file under
`scripts/probe_results/` is the evidence.

| Question | Answer | Recorded |
|---|---|---|
| **Plans and allowances** | Starter 5,000, Growth 50,000, Professional 250,000, Enterprise 1,000,000+. No free tier. Plans also gate features, which turned out to matter more than the counts. | 11-10, documentation |
| **Plan identification** | No endpoint exposes it directly, but `total_credits_consumed + credits_remaining` is the allowance and the allowance identifies the plan, so the SDK derives it rather than asking (D-11). A `plan` argument stays as an override. | 11-10, documentation |
| **Credit cost per endpoint** | Not uniform. Standard requests cost 1, price history 3, Vision 5. Costs are per endpoint, so reservations are too. | 11-10, documentation |
| **Server-side limits** | An account-level credit cap, set on the website. Blank by default, and blank means plan limits and overage apply. No per-request reservation mechanism. | 11-10, documentation |
| **Synchronisation lag** | Documented as thirty minutes or more. Measured at 7.7 minutes, with the dashboard sooner still. The documented figure is the contract; the observed one is a convenience. | 11-11, `failed_requests` |
| **Do failed requests bill?** | **No.** Recorded 2026-11-28, superseding the reading below. The probe is not the evidence either way: it sent six requests — three 404s and three it expected to be 400s but which answered 200 — and saw a delta of six, which fits "every request bills" and also fits "something else spent three during the seven-minute window". The probe's own verdict says to repeat it. It was read as *yes, for 4xx* until 2026-11-28; the retry budget and the reservation model both changed with it. | 11-11, `failed_requests`; superseded 11-28 |
| **Is cost per result?** | No, per request. Three requests returning a hundred records each cost three credits, not three hundred. | 11-11, `failed_requests` |
| **Are invalid parameters rejected?** | No, ignored. `page=not-a-number` returned 200 and a full page at full cost, so the SDK validates parameters itself. | 11-11, `failed_requests` |
| **What does a capped request return?** | `403` with `{"error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"}}`. Matched on the code, never the status. | 11-11, `capped_response` |
| **Does the cap block the usage endpoint?** | No. Usage stays readable while everything else is refused, so enforcement can still see the account while capped. | 11-11, `capped_response` |
| **Does `credits_remaining` account for the cap?** | No. With the cap set at 2 and refusing every request, the endpoint still reported 4,998 remaining. The derived allowance is the plan, not the spendable budget. | 11-11, `capped_response` |
| **Does a collection page cost more than one credit?** | No, one per request, whatever the page holds. A request returning 1 record and one returning 25 cost 2 credits together. So a sweep should ask for the largest page the API allows. | 11-12, `page_size` |
| **Does a capped rejection consume a credit?** | No. Three refusals under an active cap produced a delta of zero — the only measured case of a non-200 that is free. The SDK still stops after the first, for the reason below. | 11-12, `capped_rejection_cost` |
| **What is the maximum page size?** | 100, which is also the default. The documentation is explicit: the highest allowable `page_size` is 100. So no sweep can go faster than one request per hundred records, and asking for more is silently capped rather than refused. | 11-12, documentation |

### Open

| Question | Why it matters | Default until answered |
|---|---|---|
| **Do 5xx responses and timeouts bill?** 4xx is answered: it does not bill. | Decides whether a reservation is released when the API never really answered. | Treat no failed attempt as billed, consistent with the 4xx answer. A timeout is the one that could still surprise: the request may have been served and the answer lost. |
| **How are billing periods set?** The sample runs 7 November to 7 December, so the period looks anchored to the account rather than the calendar. | Decides when the local ledger resets. | Trust `period_start` from the endpoint and never compute a period locally. |
| **Does a response served from the API cache bill differently?** Responses carry `_cache_metadata` with a `source` field, observed only as `"api"` so far. The stage 7 sweep could not answer it: 230 responses, every one a collection page, and a collection page carries no `_cache_metadata` block at all. | If `source: "cache"` is cheaper or free, the cost model has a dimension the SDK does not model. | Assume every response bills the same. Watch the field on single-record requests, which are the only ones that carry it. |
| **Does `credits_remaining` floor at zero in overage?** | Decides whether the derived allowance survives an account going over. It is already known not to reflect the cap. | Keep the declared plan primary, the derived figure as a cross-check. |

Neither of the two questions that changed the capture budget is open any
more. A collection page costs one credit, measured; the maximum page size is
100, documented. Together they fix the Pokémon sweep at 481 requests and
481 credits, and no page-size tuning can improve on that.

Nothing left in this table changes the sweep budget, which is why none of
it blocks stage 7.

The rest can wait for evidence to arrive on its own. The `_cache_metadata`
question answers itself during the sweep, where repeat responses are
likely; the overage behaviour of `credits_remaining` answers itself the
first time an account goes over, which is not an experiment worth staging;
and 5xx responses cannot be provoked at all.

### Probes

Four of the open questions have a script under `scripts/`, each answering
one question and each stating its credit cost before it sends anything.

| Question | Script | Cost | State |
|---|---|---|---|
| Do failed requests cost credits? | `probe_failed_requests.py` | 6 | answered 2026-11-28; the 11-11 run is inconclusive, see above |
| What does a capped request return? | `probe_capped_response.py` | 1 | answered 2026-11-11 |
| Does a collection page cost more than one? | `probe_page_size.py` | ≤ 4 | answered 2026-11-12, 2 spent |
| Does a capped rejection consume a credit? | `probe_capped_rejection_cost.py` | 3 | answered 2026-11-12, 0 spent |

`probe_page_size.py` is now much cheaper than its original 26, because
per-result pricing is already ruled out: it only has to distinguish one
credit per page from two.

The cost probes run in two phases, because the thirty-minute lag makes an
immediate second reading worthless: `arm` records a baseline and sends a
known number of requests, and `read`, run later, computes the delta. No
other request may be made in between, since anything else that spends
credits lands in the same delta.

The two cap probes need the account cap set low on the website first, and
`probe_capped_response.py plan` reports the figure to set. Clear the cap
afterwards.

Each probe writes its evidence to `scripts/probe_results/<name>.json`:
the baseline, the raw responses, the delta and the verdict. When a probe
settles a question, its answer moves into the Answered table above with the
date, and the result file is what backs it up.

The procedure for each, with its prerequisites and how to decode its
delta, is in `scripts/PROBES.md`.
