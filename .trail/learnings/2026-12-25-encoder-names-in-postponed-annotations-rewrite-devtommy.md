---
title: "Encoder names in postponed annotations: rewrite only a bare name, never evaluate types with the class body in scope"
author: DevTommy
date: 2026-12-25
branch: ep17/integration
id: l-877e569b
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/binding/hints.py
---

## Decided
- Under postponed annotations, only an encoder given as a bare name is looked up in the class body, and only when the operation was written in that body. Types are always read as before, so a method can never stand in for a type. In the code: `body_encoders` in `endpoint/src/endpoint/binding/hints.py`, commit 8e92b44.
- Ownership is told by the code object's `co_qualname` and the function's globals, because a decorator can rewrite `__qualname__`.
## Tried and ruled out
- Giving `get_type_hints` the body's functions as locals and detecting a leak afterwards: a generic Pydantic class hides its arguments, so `Page[date]` was built with a method named `date`, and lambdas in markers called the class's method.
- Evaluating each encoder expression separately with the body as locals: it used the class's method for a function written outside the class, changed comprehensions, and evaluated some expressions twice.
## Watch out
- The full suite passed on both failed versions. What found the faults was comparing old and new code over thousands of generated class bodies.
