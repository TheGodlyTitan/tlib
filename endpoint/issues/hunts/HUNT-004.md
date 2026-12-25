# HUNT-004

- Scope: Selected runtime paths under `endpoint/src/endpoint` listed below.
- Focus: Remaining CPU cost on typed records, repeated calls, binding, encoding and streams after the first performance review.
- Snapshot: 5999c726020e3be5e4c405f155e249b5ee9c3d7b
- Phase: complete
- Approval: Owner approved HUNT-004 on 2026-12-25 with three concurrent GPT-6 hunters rotating as independent verifiers. All experiments are in separate copies.

## Baseline

Source and tests unchanged since [HUNT-003](HUNT-003.md). Reused its archive, isolation failure and Windows baseline. CPython 3.14.3 passed 4,223 with 1 skipped. CPython 3.12.10 passed 4,202 with 22 skipped. Minimum dependencies on 3.12 passed 3,768 with 23 skipped under tests/ only because the Congress example needs a newer Pydantic. No 3.13 available. Same commands and dependency versions as HUNT-003.

## Areas

| Area | Module | Depth | Hunter | Verifier | Stage | Checked or skipped reason |
|---|---|---|---|---|---|---|
| Records | adapters/{structure,fields,generics,stdlib,converter,pydantic,msgspec}.py | deep | decode | calls | verified | Generic and nested models, aliases, failures, type retention. PERFORMANCE-0017. |
| Encoding | adapters/{dumping,libraries}.py, codecs/{csv_codec,form_codec}.py | standard | models | decode | verified | Library selection and CSV cells. PERFORMANCE-0014 and PERFORMANCE-0016. No separate finding in dumping or form encoding. |
| Binding | binding/{plan,argument}.py, operations/arguments.py | standard | models | decode | verified | Keyword checks, declaration order and defaults. PERFORMANCE-0015. |
| Requests | engine/{requests,exchange,drivers,parts}.py, messages/{request,headers,addresses}.py | deep | calls | models | verified | Headers and path normalization. PERFORMANCE-0013 and PERFORMANCE-0018. Multipart, cache and driver controls. |
| Streams | messages/{lines,stream,async_stream}.py | standard | calls | models | verified | Fragmentation, empty chunks, CRLF, invalid charsets and closure. PERFORMANCE-0012. |
| Cross | Repeated public client calls | deep | calls | models | verified | Both client modes, 0 and 32 headers, literal paths, page decoding and batch writes. |

### Verification

Each finding was published once and independently reproduced from a fresh copy. The verified sections hold the per-environment results and corrections. The following checks support the module review.

- Records. Removing generic type retention broke `examples/pokemon/tests/test_pokemon.py::test_a_reference_resolves_to_its_entity`. Restored. Both hunter and verifier ran 947 tests. The verifier compared 50 paired controls per environment, including later mismatches, constructor refusals and aliases.
- Requests and cross-module calls. Dropping merged headers broke `tests/test_execution.py::test_a_redirect_off_the_origin_drops_every_credential[blocking-https://cdn.test/new]`. The verifier also dropped extra headers and saw six operation failures. The corrected literal path experiment passed 876 tests. The original shortcut was insufficient because it could bypass an error when the root prefix carried parameter names.
- Encoding and binding. The hunter ran 1,083 tests and the verifier 1,153. Controls included mixed libraries, CSV quoting, enums, nested form data and unknown keyword order. A scan of the same class per object remained after PERFORMANCE-0003, which addressed plain scalars only.

These are targeted checks on Windows. No live network, timing of every function or mutation of every module. No rejected or duplicate reports. The original literal path experiment is retained as evidence with a correction in Verified.

## Lanes

| ID | Branch | Candidates | Last check | Next action |
|---|---|---|---|---|
| PERFORMANCE-0012 | scratch | messages/lines.py | verified | Preserve final decoding and blank lines |
| PERFORMANCE-0013 | scratch | engine/requests.py | verified | Preserve header deletion and override order |
| PERFORMANCE-0014 | scratch | adapters/libraries.py | verified | Keep class identity checks local to a call |
| PERFORMANCE-0015 | scratch | binding/plan.py | verified | Weigh index cost on small signatures |
| PERFORMANCE-0016 | scratch | codecs/csv_codec.py | verified | Keep scalar conversion for subclasses |
| PERFORMANCE-0017 | scratch | adapters/structure.py | verified | Coordinate with PERFORMANCE-0010 in build_items |
| PERFORMANCE-0018 | scratch | messages/addresses.py | verified | Require the prefix.params check |

## Findings

Seven open, low-severity performance reports. Individual Python 3.14.3 measurements, rounded. Before and after use the same unit on each row.

| Report | Workload | Before | After | Speedup |
|---|---|---:|---:|---:|
| [PERFORMANCE-0014](../reports/PERFORMANCE-0014.md) | Encode 1,000 msgspec structs through AdapterRegistry | 3.291 ms | 0.435 ms | 7.6× |
| [PERFORMANCE-0017](../reports/PERFORMANCE-0017.md) | Decode 1,000 typed references in a generic page | 10.741 ms | 2.172 ms | 4.9× |
| [PERFORMANCE-0016](../reports/PERFORMANCE-0016.md) | Write 1,000 CSV rows with eight strings each | 6.859 ms | 4.333 ms | 1.6× |
| [PERFORMANCE-0015](../reports/PERFORMANCE-0015.md) | Bind 512 keyword arguments | 1,248.76 µs | 105.37 µs | 11.9× |
| [PERFORMANCE-0012](../reports/PERFORMANCE-0012.md) | Read a 512 KiB line in 16,384 fragments | 13.77 ms | 11.48 ms | 1.2× |
| [PERFORMANCE-0013](../reports/PERFORMANCE-0013.md) | Mock GET with 32 default headers | 144.37 µs | 121.81 µs | 1.2× |
| [PERFORMANCE-0018](../reports/PERFORMANCE-0018.md) | Mock GET to /cards, corrected guard | 79.56 µs | 68.98 µs | 1.2× |

The largest isolated gain requires an unusually wide operation. Four keywords and one model sometimes got slower. Stream timings varied, especially on short async lines. Empty input chunks had a clearer allocation effect. Repeated merges fell from three to one, although async timings varied. The two GET ratios measure different individual changes and cannot be multiplied.

### Combined check

Apply only these seven experiments to the snapshot. For PERFORMANCE-0018, include `and not prefix.params` after the root comparison. PERFORMANCE-0011 removed a different parse of the fixed root in a previous experiment. Neither that experiment nor any other proposed HUNT-003 fix is included here.

Combined results matched the HUNT-003 baseline in all three environments. From the copied package directory, set PYTHONPATH to its src directory and run `python -B -m pytest . -q -p no:cacheprovider --basetemp=FRESH --disable-warnings --tb=short` with a new temporary path per run. Replace the dot with `tests` on the minimum versions.

| Python | Dependencies | Passed | Skipped |
|---|---|---:|---:|
| 3.14.3 | Current | 4,223 | 1 |
| 3.12.10 | Current | 4,202 | 22 |
| 3.12.10 | Minimum | 3,768 | 23 |

### Public client measurements

Run the following script from each copied endpoint directory with both its src and the package directory on PYTHONPATH. Use a fresh process each time. After the test runs ended, the order was original, combined, combined, original on each interpreter. Each number is the median time in milliseconds per call over seven batches of ten. The mock transport records one request per call. Routes, clients and payload setup are outside the timer. The async case includes Runner.run.

| Python | Complete mock request | Original runs (ms) | Combined runs (ms) |
|---|---|---|---|
| 3.14.3 | POST 1,000 msgspec structs via AdapterRegistry | 3.4570, 3.4740 | 0.4820, 0.4751 |
| 3.14.3 | POST one struct | 0.0891, 0.0847 | 0.0749, 0.0730 |
| 3.14.3 | Pokémon example, 100 typed references | 1.2673, 1.2228 | 0.3565, 0.3719 |
| 3.14.3 | Scrydex example, 100 cards | 0.4986, 0.4721 | 0.4939, 0.5515 |
| 3.12.10 | POST 1,000 msgspec structs via AdapterRegistry | 3.2760, 3.2575 | 0.4566, 0.4500 |
| 3.12.10 | POST one struct | 0.0865, 0.0839 | 0.0713, 0.0729 |
| 3.12.10 | Pokémon example, 100 typed references | 1.1979, 1.1707 | 0.3496, 0.3581 |
| 3.12.10 | Scrydex example, 100 cards | 0.4621, 0.4718 | 0.5032, 0.4774 |

The batch POST improved about 7.2× and the typed page about 3.4× on Python 3.14. Scrydex uses a different model conversion path. Its timings were flat to slower. These fixtures repeat records for a controlled page size. They do not measure live services or the separate Scrydex SDK. Single-object POST includes path and header changes, so it cannot establish a single-object encoding gain. BatchClient explicitly selects AdapterRegistry because the default adapter rejects msgspec structs.

```python
import asyncio
import json
from pathlib import Path
from statistics import median
from timeit import repeat

import msgspec

import endpoint
from endpoint import AdapterRegistry, Client
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from examples.pokemon.client import PokeAPI
from examples.scrydex.client import Scrydex

root = Path("examples")
assert Path(endpoint.__file__).is_relative_to(Path.cwd() / "src")
page = json.loads((root / "pokemon/tests/fixtures/page_1.json").read_bytes())
page.update(count=100, next=None, results=page["results"] * 50)
wire = MockTransport([Route.json("GET", "/api/v2/pokemon", page)])
with PokeAPI(transport=wire) as client:
    call = lambda: client.pokemon.list(limit=100)
    assert [row.name for row in call().items] == ["bulbasaur", "ivysaur"] * 50
    print("references", median(repeat(call, repeat=7, number=10)) * 100)
    assert len(wire.calls) == 71

card = json.loads((root / "scrydex/tests/fixtures/card.json").read_bytes())
body = dict(page=1, page_size=100, count=100, total_count=100, data=[card] * 100)
route = Route.json("GET", "/pokemon/v1/expansions/me2/cards", body)
mock  = AsyncMockTransport([route])
api   = Scrydex("test-key", "team-1", transport=mock)
with asyncio.Runner() as runner:
    call = lambda: runner.run(api.pokemon_expansions.cards.list("me2"))
    assert [row.id for row in call().items] == [card["id"]] * 100
    print("cards", median(repeat(call, repeat=7, number=10)) * 100)
    assert len(mock.calls) == 71
    runner.run(api.close())
class BatchClient(Client):
    ADAPTER = AdapterRegistry


class Entry(msgspec.Struct):
    id: int


for size in (1, 1000):
    rows = [Entry(i) for i in range(size)]
    wire = MockTransport([Route("POST", "/rows", content=b"ok")])
    with BatchClient(host="https://bench.test", transport=wire) as client:
        call = lambda: client.request("POST", "/rows", bytes, body=rows)
        assert call() == b"ok"
        assert wire.last.content == msgspec.json.encode(rows)
        print("post", size, median(repeat(call, repeat=7, number=10)) * 100)
        assert len(wire.calls) == 71
```

## Questions

No new owner decisions. The HUNT-003 cache format question remains pending.
