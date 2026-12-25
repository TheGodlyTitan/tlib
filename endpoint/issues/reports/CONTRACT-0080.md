---
id: CONTRACT-0080
title: "A non-bool `auth=` or `AUTH` is accepted and counts as true"
type: contract
severity: low
status: rejected
where: "src/endpoint/components/base.py:285"
symbol: "sends_auth"
files:
  - "src/endpoint/components/base.py"
  - "src/endpoint/operations/base.py"
depends: []
after: []
known_as:
  - "HUNT-001/auth.none-E1"
question: ""
answer: ""
note: "the behavior is real, but both names are typed `bool | None` and `mypy --strict` refuses `NoAuth()` in both places (run). The credential goes only to the client's own origin. auth.none-01 removes the one text that invited it, so the rejections in operations.base and components.base are right"
commits: []
duplicate_of: ""
---

## Problem

- Problem:   An auth object given where a `bool` belongs is silently read as "sign the request". The author may have meant other credentials, or none.

## Evidence

- Evidence:
  ```python
  class Status(Namespace[dict]):
      @operation.get("/x", auth=NoAuth())
      def health(self) -> dict: ...

  class Open(Namespace[dict]):
      AUTH = NoAuth()
      @operation.get("/x")
      def health(self) -> dict: ...
  ```
  Each mounted on a client with `auth=BearerAuth("SECRET")` sends `Authorization: Bearer SECRET`.

## Cause

the behavior is real, but both names are typed `bool | None` and `mypy --strict` refuses `NoAuth()` in both places (run). The credential goes only to the client's own origin. auth.none-01 removes the one text that invited it, so the rejections in operations.base and components.base are right

## Context

HUNT-001/auth.none-E1. local/endpoint/hunts/001/original/modules/auth.none.md:39-44

## Fix

Use False to disable credentials. See HUNT-001/auth.none-01.

## Test

- Evidence:  The script in auth.none-01. A check that refuses anything but `bool` or `None` when the class is defined would catch it; not tested.

## Verified

- Verdict:   rejected -- the behavior is real, but both names are typed `bool | None` and `mypy --strict` refuses `NoAuth()` in both places (run). The credential goes only to the client's own origin. auth.none-01 removes the one text that invited it, so the rejections in operations.base and components.base are right
