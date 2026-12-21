---
title: "Endpoint gets one class or one job per module, in packages by subject"
author: DevTommy
date: 2026-12-21
branch: main
cost: { minutes: 15, tokens: 71120 }
id: l-407c3dae
scope: repo
status: active
replaces: l-797107f1
src: agent
touches:
  - endpoint/development/proposals/000-directory-restructure/proposal.md
  - endpoint/pyproject.toml
---

## Decided
- The owner prefers one class or one responsibility per module, even at the cost of more files. The layout applying it is proposed and awaits approval. In the code: `endpoint/development/proposals/000-directory-restructure/proposal.md`.
## Tried and ruled out
- Grouping related classes in four layered packages. The owner asked for a finer split.
- Path templates beside mounts. Mounts need the client and the client needs path templates, so the package failed to import. They go with requests and responses. In the code: `PathTemplate`, `BaseClient`, `Mount`.
- One umbrella package for declarations with packages inside it. The import standard allows one level.
## Watch out
- A module named like a function its package exports gets hidden by it. In the code: `operation`, `namespace`, `resource`.
- The split makes importing Endpoint about 145 ms slower on Windows.
- `py.typed` was declared in `endpoint/pyproject.toml` but missing on 2026-12-21, so installed users got `Any`. The repo's own mypy run cannot notice. Check types against an installed wheel.
- The endpoint suite needs `msgspec`; neither local interpreter had it.
