---
title: "Endpoint's one-job-per-module layout is in place and a test enforces it"
author: DevTommy
date: 2026-12-21
branch: endpoint-restructure
cost: { minutes: 1, tokens: 3706 }
id: l-c9b23fc8
scope: repo
status: active
replaces: l-407c3dae
src: agent
touches:
  - endpoint/tests/test_layers.py
  - endpoint/docs/architecture.md
  - endpoint/src/endpoint/engine/runtime.py
---

## Decided
- The owner prefers one class or one responsibility per module, even at the cost of more files, and had the proposed layout implemented. Errors stay grouped by what failed, because most are only a docstring. In the code: `endpoint/tests/test_layers.py` enforces the layer order.
- The client's stored request plans are typed loosely on purpose, because naming their type there recreates an import loop. In the code: `Runtime.plans`.
## Tried and ruled out
- Grouping related classes in four layered packages. The owner asked for a finer split.
- Path templates beside mounts. Mounts need the client and the client needs path templates, so the package failed to import. In the code: `PathTemplate`, `BaseClient`, `Mount`.
- One umbrella package for declarations with packages inside it. The import standard allows one level.
## Watch out
- A module named like a function its package exports gets hidden by it. In the code: `operation`, `namespace`, `resource`.
- The feared 145 ms import slowdown did not appear: it measured 10 to 25 ms, so lazy loading is not worth adding for it.
- The repo's own mypy run cannot notice a missing `py.typed`, because it reads the source. Check types against an installed wheel.
- OneDrive can refuse to delete a directory in this workspace. Scripts should delete files, not whole directories.
