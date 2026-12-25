"""Run the stage's tests against one-line mutants, each in its own copy."""
import shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).parent
PY = sys.executable
S = "fetch/page_walk.py"; F = "fetch/fetcher.py"; R = "resources/resource.py"
ST = "storage/storage.py"; ER = "storage/repositories/entity_repository.py"
CR = "storage/repositories/card_repository.py"; RT = "clients/runtime.py"
BC = "clients/base_client.py"; AC = "account/access.py"; AP = "api/client.py"
M = [
 ("shield removed", F, "await asyncio.shield(saving)", "await saving"),
 ("no wait after cancel", F, "            await saving\n            raise", "            raise"),
 ("plan not read first", F, "        await self._access.read()\n", ""),
 ("require_session dropped in buy", F, "        self._api.require_session(request.path)\n", ""),
 ("endpoint ttl ignored", F, "if self._ttl is not None and utcnow()", "if False and utcnow()"),
 ("BEGIN deferred", ST, "BEGIN IMMEDIATE", "BEGIN"),
 ("no rollback", ST, "                await conn.rollback()\n", ""),
 ("close skips writing lock", ST, "async with self._opening, self._writing:\n            self._closed", "async with self._opening:\n            self._closed"),
 ("no writer lock", ST, "async with self._writing:\n            # Taken", "if True:\n            # Taken"),
 ("vacuum no lock", ST, "async with self._writing:\n            await conn.execute(\"VACUUM\")", "if True:\n            await conn.execute(\"VACUUM\")"),
 ("rows() ignores features in _find", S, "page.ids, features=self._features,", "page.ids,"),
 ("find check dropped", S, "return page if len(current) == len(page.ids) else None", "return page"),
 ("total check in _load dropped", S, "page is not None and self._total in (None, page.total_count)", "page is not None"),
 ("changed ignores replayed", S, "changed = self._replayed and page.total_count != self._total", "changed = self._total is not None and page.total_count != self._total"),
 ("never changed", S, "changed = self._replayed and page.total_count != self._total", "changed = False"),
 ("replay kept on restart", S, "                        self._replay = False\n", ""),
 ("complete always", S, "self.progress.complete = len(self._held) >= (self._total or 0)", "self.progress.complete = True"),
 ("coverage with q", S, "if self._q is None and self.progress.complete:", "if self.progress.complete:"),
 ("synced_at is newest", S, "min(self._oldest or fetched_at, fetched_at)", "max(self._oldest or fetched_at, fetched_at)"),
 ("coverage features all served", S, "features=await self._repository.features_held(self._held),", "features=self._fetcher.served,"),
 ("page served on replay", S, "served   = () if replayed else self._fetcher.served", "served   = self._fetcher.served"),
 ("page served never", S, "served   = () if replayed else self._fetcher.served", "served   = ()"),
 ("page not replayed flag", S, "                replayed = replayed,\n            )\n        return Page", "                replayed = False,\n            )\n        return Page"),
 ("decode body not row", S, "if row is None:", "if True:"),
 ("empty page not end", S, "done    = not page.records or seen", "done    = seen"),
 ("given not reset/dup", S, "if id in given:", "if False:"),
 ("page limit default", S, "limit=sys.maxsize", "limit=1000"),
 ("as_of dropped", S, "            self.progress.as_of       = fetched_at\n", ""),
 ("buy ignores features (walk)", S, "self._fetcher.buy(request, self._features)", "self._fetcher.buy(request)"),
 ("offline check in get dropped", R, "if self._fetcher.offline:", "if False:"),
 ("get replay unflagged", R, "self._repository.store(stored, replayed=True)", "self._repository.store(stored)"),
 ("get un-rowable rebuys", R, "            if not ids:\n", "            if False:\n"),
 ("get own id not api id", R, "self._repository.get(*ids, features=features)", "self._repository.get(id, features=features)"),
 ("buy without served", R, "                response, served=self._fetcher.served,\n", "                response,\n"),
 ("expansion count unscoped", R, "await self._repository.count(expansion_id)", "await self._repository.count()"),
 ("is_held ignores features", R, "            features=features,\n        )\n\n    def _walk", "        )\n\n    def _walk"),
 ("limit unchecked expansion", R, "        check_limit(limit)\n        if await self._is_held(pages", "        if await self._is_held(pages"),
 ("no savepoint rollback", ER, "                await self.execute(\"ROLLBACK TO record\")\n", ""),
 ("features_held max", CR, "coalesce(min({column}), 1)", "coalesce(max({column}), 1)"),
 ("replay flag case dropped", CR, "} if replayed else {}", "} if False else {}"),
 ("entity ttl ignored", RT, "math.inf if ttl is None else ttl.total_seconds()", "math.inf"),
 ("storage not closed if api fails", RT, "        try:\n            await self.api.close()\n        finally:\n            await self.storage.close()", "        await self.api.close()\n        await self.storage.close()"),
 ("storage never closed", RT, "            await self.storage.close()", "            pass"),
 ("enter does not close", BC, "            await self.close()\n            raise", "            raise"),
 ("plan lock dropped", AC, "async with self._reading:", "if True:"),
 ("max_response_bytes dropped", RT, "            max_response_bytes=settings.max_response_bytes,\n", ""),
]
def run(i):
    name, f, a, b = M[i]
    d = HERE / f"mut/{i}"
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(HERE / "review4", d, ignore=shutil.ignore_patterns("src_orig", "probe", "__pycache__", ".pytest_cache"))
    p = d / "src/scrydex" / f
    s = p.read_text(encoding="utf-8")
    if s.count(a) != 1:
        return f"BADMUT {name} ({s.count(a)})"
    p.write_text(s.replace(a, b), encoding="utf-8")
    try:
        r = subprocess.run([PY, "-m", "pytest", "-q", "-x", "tests/unit/resources", "tests/unit/clients", "tests/unit/storage", "tests/unit/account"],
                           cwd=d, capture_output=True, text=True, timeout=150)
    except subprocess.TimeoutExpired:
        return f"killed (timeout) {name}"
    return (f"SURVIVED {name}" if r.returncode == 0 else f"killed {name}: " + next((l[:110] for l in r.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))), "?"))
with ThreadPoolExecutor(6) as pool:
    for line in pool.map(run, range(len(M))):
        print(line, flush=True)
