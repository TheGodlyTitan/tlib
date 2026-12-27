---
title: "Endpoint reads a type argument written as text in the module, not in its class's scope"
author: DevTommy
date: 2026-12-26
branch: main
cost: { minutes: 28, tokens: 533427 }
id: l-647433dd
scope: repo
status: active
src: agent
touches:
  - local/endpoint/refactors/01-whole-package.md
  - ".agents/skills/bug-hunt/scripts/issues.py"
---

## Decided
- `type_argument` keeps its own few lines for reading a quoted argument such as `Link["Card"]`, though they look like a copy of `written_arguments`. The two read in different scopes. A quoted base argument is written inside a class, where that class's type parameters are visible. An argument in `Link["Card"]` is written outside the class, where they are not.
- A client refuses every setting it cannot await in one hook, before it makes a transport. A new hook or credential method that may be a coroutine belongs there, or a refused blocking client leaves an HTTPX client open.
Whoever finds a bug, in any kind of task, files it in the project's issue registry as unverified. The owner asked for this on 2026-12-26: the registry is where bugs are tracked, and one mentioned only in a chat, a review or another report is lost.

In the code: `python .agents/skills/bug-hunt/scripts/issues.py PROJECT add DRAFT --submission TOKEN`.

## Tried and ruled out
- Replacing those lines with `written_arguments`, as item 14 of the 2026-12-25 refactoring review proposed. A target sharing its name with the class's type parameter then resolves to the parameter, and a call that worked raises `DefinitionError`. The review's own comparison did not cover that case.
Leaving out bugs that the current changes already fix, and noting a related bug only in the Context of another report. The owner rejected both.

## Watch out
- Code moved out of a module that must be fully covered needs its new module listed too, or it silently drops to the 95% limit.

In the code: `binding/generics.py` (`type_argument`), `adapters/generics.py` (`written_arguments`, `resolve_names`), `clients/base.py` and `clients/client.py` (`check_awaited`), `scripts/check_coverage.py` (`COMPLETE`); test `test_a_target_written_as_text_is_not_the_classs_own_parameter`.
A bug whose fix is not committed still gets a report. It stays unverified, with a note saying where the fix is, because a fixed report needs commits and an independent check.
