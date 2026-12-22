---
title: "Endpoint's path templates belong below the client, not with the declarations"
author: DevTommy
date: 2026-12-21
branch: main
cost: { minutes: 11, tokens: 287501 }
id: l-797107f1
scope: repo
status: active
src: agent
touches:
  - endpoint/development/proposals/000-directory-restructure/proposal.md
  - endpoint/pyproject.toml
  - endpoint/src/endpoint/runtime.py
  - endpoint/src/endpoint/operations.py
  - endpoint/src/endpoint/client.py
  - endpoint/src/endpoint/pipeline.py
  - endpoint/src/endpoint/binding.py
  - endpoint/src/endpoint/params.py
  - endpoint/src/endpoint/request.py
---

## Decided
- Proposed, awaiting the owner: group Endpoint's flat modules into four layered packages and keep one public import root. In the code: `endpoint/development/proposals/000-directory-restructure/proposal.md`.
## Tried and ruled out
- Putting path templates in the declarations package. Mounts need the client and the client needs path templates, so the package failed to import. Placing them with requests and responses removes the cycle. In the code: `PathTemplate`, `BaseClient`, `Mount`.
- Folders by kind such as utils or types: one adapter change would touch three folders, and the coding standard requires domain names.
## Watch out
- `py.typed` was declared in `endpoint/pyproject.toml` but missing on 2026-12-21, so installed users got `Any` for everything. The repo's own mypy run reads the source and cannot notice. Check types against an installed wheel.
- Neither local interpreter had `msgspec`, so the endpoint suite fails at collection there. Use an environment with the `dev` extra.
