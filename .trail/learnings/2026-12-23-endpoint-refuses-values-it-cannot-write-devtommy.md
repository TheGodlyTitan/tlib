---
title: "Endpoint refuses values it cannot write as text, but allows a class with its own text form"
author: DevTommy
date: 2026-12-23
branch: endpoint-restructure
cost: { minutes: 38, tokens: 740619 }
id: l-8543e3ef
scope: repo
status: active
src: agent
---

## Decided
- A value with no text form is refused instead of sent as its Python repr. A class that defines its own text form is allowed, because SDKs send identifiers of their own types. In the code: `query_scalar`.
- A mount path may be given by keyword or by position. The keyword is the documented form; the position frees the name `path` for a placeholder. In the code: `namespace`, `resource`.
- An annotation that cannot be resolved is refused, not guessed. Guessing sent request options in the query.
## Tried and ruled out
- Telling "has its own text form" by comparing `__str__` with object's alone. `int` and `float` inherit object's, so every number was refused; they are named explicitly.
## Watch out
- A declaration may not take a name Endpoint uses, so a new attribute on a client or component takes that name from every SDK. In the code: `CLIENT_NAMES`, `COMPONENT_NAMES`.
