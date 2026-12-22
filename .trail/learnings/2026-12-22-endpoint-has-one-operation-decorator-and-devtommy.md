---
title: "Endpoint has one operation decorator, and components with logic still need a tree per mode"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 7, tokens: 94981 }
id: l-4e31707f
scope: repo
status: active
replaces: l-384c3f4d
src: agent
touches:
  - endpoint/src/endpoint/operations/decorators.py
---

## Decided
- One `operation` decorator serves both modes and takes the mode from the component it is on. HTTP methods are attributes of it, as in `operation.get`. In the code: `endpoint/src/endpoint/operations/declared.py`, `endpoint/src/endpoint/operations/decorators.py`.
- The owner approved leaving one declaration for both modes unbuilt.
## Tried and ruled out
- Choosing the mode from def or async def. 63 of 91 awaited declarations in the examples use plain def and were rejected.
- Importing bare names such as get or delete. An operation of the same name hides them for the rest of the class body.
- One declaration for both modes. It passes mypy and pyright if `Operation.__get__` is overloaded on the component's type and the mode is a class parameter. It cannot hold a method that calls other operations, because one body cannot both block and await, so the twin generator would have to stay too.
## Watch out
- Type checkers do not report an async def on a blocking component, or a component mounted on a client of the other mode. Both raise `DefinitionError` when run. In the code: `Operation.__set_name__`, `Mount.check_mode`.
- A mounted component must be declared at module level, tests included, or its annotation cannot be resolved.
