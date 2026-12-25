import sys
from pathlib import Path
root = Path(sys.argv[1]) / "src/scrydex"
def r(f, a, b):
    p = root / f
    s = p.read_text(encoding="utf-8")
    assert s.count(a) == 1, (f, a, s.count(a))
    p.write_text(s.replace(a, b), encoding="utf-8")

r("storage/storage.py", """        conn = await self.connection()
        async with self._writing:
            # Taken now, so a writer in another process cannot come between.
            await conn.execute("BEGIN IMMEDIATE")
            try:
                yield""", """        await self.connection()
        async with self._writing:
            conn = await self.connection()
            try:
                await conn.execute("BEGIN IMMEDIATE")
                yield""")
r("storage/repositories/coverage_repository.py",
  'f"{column} = max(excluded.{column}, scrydex_coverage.{column})"',
  'f"{column} = excluded.{column}"')
r("storage/repositories/coverage_repository.py",
  "self, scope: str, held: int, *, features: Collection[Feature] = (),\n    )",
  "self, scope: str, held: int, *, features: Collection[Feature] = (), ttl: float = float('inf'),\n    )")
r("storage/repositories/coverage_repository.py",
  'f"AND record_count <= ?{features_filter(features)}",',
  'f"AND record_count <= ?{features_filter(features)}{fresh_filter(ttl, \'synced_at\')}",')
r("clients/runtime.py", "self.api, self.storage, self.access, settings.endpoint_ttl,",
  "self.api, self.storage, self.access,\n            min((t for t in (settings.endpoint_ttl, ttl) if t is not None), default=None),")
r("fetch/fetcher.py", """            await saving
            raise""", """            while not saving.done():
                try:
                    await asyncio.shield(saving)
                except asyncio.CancelledError:
                    pass
            raise""")
r("resources/resource.py", "            features=features,\n        )\n\n    def _walk",
  "            features=features,\n            ttl=self._repository._ttl,\n        )\n\n    def _walk")
r("fetch/page_walk.py", "if page is not None and self._total in (None, page.total_count):",
  "if page is not None and (self._replayed or self._total in (None, page.total_count)):")
