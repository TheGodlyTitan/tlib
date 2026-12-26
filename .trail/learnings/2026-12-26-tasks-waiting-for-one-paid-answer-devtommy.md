---
title: "Tasks waiting for one paid answer share the call and its failure, not a lock"
author: DevTommy
date: 2026-12-26
branch: main
cost: { minutes: 1, tokens: 1840 }
id: l-26e0fac7
scope: repo
status: active
src: agent
---

## Decided
- Tasks that want the same answer share one call, which has a task of its own. Everyone waiting gets its failure. A task that waited for a success looks in storage again, because the answer may be older than an event or lack what that task needs.
- A refusal by the plan concerns only the task that asked for more, so it is not shared.
- A task counts as waiting from the moment it arrives, before it looks in storage. When the last one leaves, the call is cancelled, but an answer that has arrived is stored first.

## Tried and ruled out
- Holding a lock per request through the send: when it fails, each waiter sends again in turn. 30 reads of a missing card took 3.46 s and 30 requests, against 0.20 s and 1.
- Forgetting the call as soon as it ends: tasks still queued to look in storage never saw the failure, and sent again (15 requests instead of 1). The last call has to stay visible to every task that arrived before it ended.
- Counting a task only once it waits for the call: if the first task is cancelled while a second is still looking in storage, the request is dropped and sent again.
- Letting a sync that waited look in storage again: a sync that could not record itself as done made every waiting sync buy in turn. It takes the other sync's result instead.
- Sharing the decoded record: a sync then got a failure that concerned only the read. Only the purchase is shared.

## Watch out
- `pytest.raises(asyncio.CancelledError)` around a cancelled task also swallows the cancellation of an `asyncio.timeout` outside it, so a test with a time limit can pass however long it takes. Wait for the task with `asyncio.wait` and a timeout.
- Any other lock held while sending has the same fault. The plan read had it.
- On Python 3.13 and later, cancelling an asyncio server's serve_forever hangs up on clients not answered yet. The webhook listener waits on a plain future instead.
- The database runs in a thread that outlives its test unless the client is closed, and pytest then never exits. Open clients in fixtures that always close them.

In the code: scrydex-rewrite/src/scrydex/utils/shared_calls.py, shared_call.py, shared_entry.py, account/access.py, fetch/page_walk.py, events/receiver.py; tests/unit/resources/test_shared_answers.py
