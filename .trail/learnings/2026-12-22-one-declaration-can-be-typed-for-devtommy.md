---
title: "One declaration can be typed for both modes, but methods with logic still need two trees"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 32, tokens: 328328 }
id: l-384c3f4d
scope: repo
status: active
src: agent
touches:
  - ".github/workflows/ci.yml"
  - endpoint/CHANGELOG.md
  - endpoint/README.md
  - endpoint/docs/architecture.md
  - endpoint/docs/compatibility.md
  - endpoint/docs/execution.md
  - endpoint/docs/getting-started.md
  - endpoint/docs/guides/clients.md
  - endpoint/docs/guides/reliability.md
  - endpoint/docs/reference.md
---

## Decided
- Proposed, awaiting the owner: one operation decorator whose mode comes from the component it is on, and method decorators as attributes of it. In the code: `local/tasks/endpoint/019-unified-operation/proposal.md`, `local/tasks/endpoint/020-method-decorators/proposal.md`.
## Tried and ruled out
- Choosing the mode from def or async def. 63 of 91 awaited declarations in the examples use plain def and were rejected.
- Importing bare names such as get or delete. An operation of the same name hides them for the rest of the class body.
- One declaration for both modes. It passes mypy and pyright if `Operation.__get__` is overloaded on the instance's type and the mode is a class parameter, so the reason in `endpoint/docs/execution.md` is wrong. It still cannot hold a method that calls other operations, because one body cannot be both blocking and awaited.
## Watch out
- A component mounted on a client of the other mode is not reported until a call fails. In the code: `Mount.__get__`.
