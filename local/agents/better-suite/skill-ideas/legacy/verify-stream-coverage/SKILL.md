---
name: verify-stream-coverage
description: Implement or fix asynchronous pagination and collection sync when pages populate a local store and completion metadata controls later reads.
---

# Verify stream coverage

Trace the iterator from creation to exhaustion. Track four quantities separately for each page. Record the server total, rows committed, records yielded and current live rows in scope. Use the resource's canonical collection path for coverage, including the parent when scoped.

1. Preserve lazy source selection. For a routed search, check metadata before iteration, after the first item and after exhaustion. Publish the source when chosen and first-page count and timestamp when available.
2. Keep query, include and scope parameters stable across page requests. Store each complete stamped page in its own transaction before yielding where that is the ingestion contract. Release the transaction before handing control to the consumer.
3. Count full pages toward the server total even when the caller receives only a slice. A short nonempty page can have successors. Stop on an empty page, a satisfied total or a reached limit.
4. Keep completion logic on normal exhaustion. Cleanup also runs on cancellation and early close. A complete filtered result can set result metadata but cannot establish collection coverage. For unfiltered walks, check the number actually stored against the total before recording coverage.

## Exercise a three-record fixture

Serve two records then one, with an advertised total of three and fresh temporary storage per case.

| Consumer | Expected observation |
| --- | --- |
| Close after one item | First page persisted, second page unrequested, no completion claim |
| Exhaust with limit one | Two stored, one yielded, incomplete |
| Exhaust an unfiltered walk | Three stored and yielded, coverage recorded |
| Exhaust a filtered search | Three yielded, no collection coverage |
| Return an empty second page | Stop without claiming all three |
| Raise during the second page write | First commit survives, failed page rolls back |

Also test a limit inside the final page. The stored count can reach the total while the yielded count falls short. Verify a later read checks live counts after a row disappears.
