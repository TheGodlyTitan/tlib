# Module: cache.sqlite

- Stage: verified
- File: endpoint/src/endpoint/cache/sqlite.py

## cache.sqlite-01: `close()` while another thread uses the store crashes Python

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/cache/sqlite.py:100`. `SQLiteCache.close`, line 100
- Files: `endpoint/src/endpoint/cache/sqlite.py`, `endpoint/tests/test_cache.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The class says "Threads may share one store". Every method takes the lock except `close`. An application that closes its store at shutdown while a worker thread is still in a call gets a segmentation fault, not an exception.

### Evidence

```python
import threading
from endpoint import SQLiteCache
for n in range(100):
    s = SQLiteCache(":memory:")
    def work():
        try:
            while True: s.set("a", b"x"*10000); s.get("a")
        except Exception: pass
    t = [threading.Thread(target=work) for _ in range(4)]; [x.start() for x in t]
    s.close(); [x.join() for x in t]
print("survived")
```
Python 3.12.10 and 3.14.3 on Windows, with `:memory:` and with a file: `Segmentation fault`, exit 139.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/cache/sqlite.py:99-101`:

```python

    def close(self) -> None:
        """Close the underlying database connection."""
```

### Context

- **Callers:** `SQLiteCache` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

None to the code. One worker thread in constant use and one `close()` crashed 26, 29, 21 and 29 of 30 runs (3.12 memory and file, 3.14 memory and file). It also meets the class's own advice for `AsyncClient`: cancelling a task leaves its `asyncio.to_thread` call running, and closing the store then crashed 8 of 20 runs on 3.12 and 4 of 20 on 3.14 with 8 tasks. Not high, because it needs a call in progress at the moment of closing. With the fix no run crashed: all four worker cases on both versions, and the cancelled tasks.

**First proposal:**

```python
def close(self) -> None:
    """Close the underlying database connection."""
    with self._lock:
        self.connection.close()
```
With it the script prints `survived` on both, exit 0.

**Trade-offs and behavior changes:**

`close` now waits for the call in progress, which can be as long as SQLite's 5 second lock wait. A call made after `close` raises `ProgrammingError` as before. Closing twice still works (checked). `tests` (1603 passed, 1 skipped), ruff and mypy pass with this fix alone.

### Test

```python
def test_closing_waits_for_the_call_in_progress(tmp_path):
    store  = SQLiteCache(str(tmp_path / "cache.db"))
    closer = Thread(target=store.close)
    with store._lock:
        closer.start()
        closer.join(0.2)
        assert closer.is_alive()
    closer.join()
```
It fails on the current code and passes with the fix.

The hunt named no test file. `endpoint/tests/test_cache.py` is where tests of this code are now.

### Verified

confirmed -- access violation (0xc0000005) on 3.12 and 3.14, in memory and on file, in child processes

## cache.sqlite-02: A failed commit leaves the transaction open and locks other processes out

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/cache/sqlite.py:77-98`. `SQLiteCache.set`, `delete`, `clear`, lines 77 to 98
- Files: `endpoint/src/endpoint/cache/sqlite.py`, `endpoint/tests/test_cache.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `commit` raises "database is locked", nothing rolls back. The store keeps a write lock until its next successful write. A client that then only reads cache hits may not write for a long time. Meanwhile other processes sharing the file can neither read nor write it.

### Evidence

```python
path  = os.path.join(tempfile.mkdtemp(), "c.db")
store = SQLiteCache(path)
store.connection.execute("PRAGMA busy_timeout=100")
other = sqlite3.connect(path, timeout=0.1, isolation_level=None)
other.execute("BEGIN"); other.execute("SELECT * FROM response_cache").fetchall()
try: store.set("a", b"1")
except Exception as e: print("set:", e)
other.execute("COMMIT")
print("in_transaction after other left:", store.connection.in_transaction)
for sql in ("SELECT * FROM response_cache", "DELETE FROM response_cache"):
    try: other.execute(sql).fetchall(); print("other ok:", sql)
    except Exception as e: print("other:", sql.split()[0], e)
```
Python 3.12.10 and 3.14.3:
```
set: database is locked
in_transaction after other left: True
other: SELECT database is locked
other: DELETE database is locked
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/cache/sqlite.py:76-99`:

```python
        expires_at = time.time() + seconds if seconds else None
        with self._lock:
            self.connection.execute(
                "INSERT OR REPLACE INTO response_cache "
                "(key, value, expires_at) VALUES (?, ?, ?)",
                (key, value, expires_at),
            )
            self.connection.commit()

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        with self._lock:
            self.connection.execute(
                "DELETE FROM response_cache WHERE key = ?",
                (key,),
            )
            self.connection.commit()

    def clear(self) -> None:
        """Remove every entry."""
        with self._lock:
            self.connection.execute("DELETE FROM response_cache")
            self.connection.commit()

```

### Context

- **Callers:** `SQLiteCache` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** cache.sqlite-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

None to the code. It edits other methods than cache.sqlite-01, and both apply together.

**First proposal:**

Let the connection commit or roll back ([documented](https://docs.python.org/3/library/sqlite3.html#how-to-use-the-connection-context-manager)). In `set`, `delete` and `clear`, write `with self._lock, self.connection:` and remove the `self.connection.commit()` line:
```python
with self._lock, self.connection:
    self.connection.execute("DELETE FROM response_cache")
```

**Trade-offs and behavior changes:**

A write that fails to commit is now dropped, where before it could be committed by a later call. That is right for a cache. Output with the fix: `in_transaction ... False`, both `other ok`. `set` to a file: median 17.6 and 19.4 ms before, 17.9 and 18.9 ms after, so no change. `tests` (1603 passed, 1 skipped), ruff and mypy pass with this fix alone.

### Test

```python
def test_a_failed_commit_leaves_no_transaction_open(tmp_path):
    path  = str(tmp_path / "cache.db")
    store = SQLiteCache(path)
    store.connection.execute("PRAGMA busy_timeout=50")
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT * FROM response_cache").fetchall()
    with pytest.raises(sqlite3.OperationalError):
        store.set("a", b"1")
    other.execute("COMMIT")
    other.close()
    assert not store.connection.in_transaction
    store.close()
```
It fails on the current code and passes with the fix.

The hunt named no test file. `endpoint/tests/test_cache.py` is where tests of this code are now.

### Verified

confirmed -- the proposed test fails today (`in_transaction` stays True) and passes with the fix

## cache.sqlite-03: Nothing checks that `delete` and `clear` are saved

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/cache/sqlite.py:85-92`, `endpoint/src/endpoint/cache/sqlite.py:85-98`. `SQLiteCache.delete` and `clear`, lines 85 to 98
- Files: `endpoint/tests/test_cache.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Without its commit, a removal looks done on the same connection, but is lost on restart and unseen by other processes. No test notices, so `clear()` at logout could stop working unseen.

### Evidence

Mutations 16 and 17 below: the full `tests` folder passes without either commit.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 16 | 90 | No commit in `delete` | full | survived | cache.sqlite-03 |
| 17 | 97 | No commit in `clear` | full | survived | cache.sqlite-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/cache/sqlite.py:84-99`:

```python

    def delete(self, key: str) -> None:
        """Remove `key`, whether or not it was present."""
        with self._lock:
            self.connection.execute(
                "DELETE FROM response_cache WHERE key = ?",
                (key,),
            )
            self.connection.commit()

    def clear(self) -> None:
        """Remove every entry."""
        with self._lock:
            self.connection.execute("DELETE FROM response_cache")
            self.connection.commit()

```

### Context

- **Callers:** `SQLiteCache` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`.

### Fix

Add to `tests/test_cache.py`:
```python
@pytest.mark.parametrize("remove", [
    lambda store: store.delete("a"), lambda store: store.clear(),
], ids=["delete", "clear"])
def test_a_removal_survives_reopening_a_sqlite_store(tmp_path, remove):
    path  = str(tmp_path / "cache.db")
    first = SQLiteCache(path)
    first.set("a", b"1")
    remove(first)
    first.close()

    second = SQLiteCache(path)
    assert second.get("a") is None
    second.close()
```

**Trade-offs and behavior changes:**

None. Test only; it passes on the current code.

### Test

The test above fails for each of the two mutations.

### Verified

confirmed -- mutations 16 and 17 rerun: each passes the full `tests` folder and fails the proposed test

## Considered

- `get` drops the lock before it deletes an expired row, so it may delete a fresh one written in between. The cost is one full request.
- Expired rows are never swept, and the blocking calls run on the event loop: both are said in the class notes (I-046).
- The store makes no context manager, and the client does not close it. The caller made it, so the caller closes it.
- `path` is typed `str` though `sqlite3` also takes a `Path`. Widening it is a feature, not a fault.
- The file holds response bodies in plain form with the default file permissions. It is a cache the caller chose to put on disk, and `Set-Cookie` is left out.

Every mutation tried is in `../original/modules/cache.sqlite.md`.

## Minor

- none

## Unproven

- none
