---
module: <package.module>
commit: <short hash>
python: [<versions tested>]
verdict: sound | minor changes | needs work
status: reviewed | verified
baseline: <passed, skipped, failed>
---
# <package.module>

<!-- The verdict counts only open findings whose "Fix in" is this module. -->

## Summary
| ID | Finding | Fix in | Type | Severity | Status | Depends on | Decision |
|---|---|---|---|---|---|---|---|
| 01 | <short title> | this module | bug | low | unverified | none | no |

**Fix order:** <IDs in order, and which share code>

## <package.module>-01: <what goes wrong, in plain words>
- **Fix in:** `<full name of the module that needs the change>`
- **Where:** `<symbol>`, lines <n-n>
- **Type:** bug | contract | boundary | naming | simplicity | performance | test | security | concurrency | resource | compatibility | typing | docs | other
- **Severity:** high | medium | low, because <who hits it, and how often>
- **Status:** unverified | confirmed | revised | rejected | duplicate of <ID>
- **Depends on:** <IDs, or none>
- **Covers:** <IDs of duplicates this finding replaces, or none>
- **Decision:** no | yes: <the question, and a recommended default>

**Problem:** <what happens, when, and what the user sees>

**Evidence**
```python
<smallest complete script, including imports>
```
```text
<real output, with the versions it ran on>
```

**Fix** (`patches/<ID>.patch`)
```python
<the final version only>
```

**Behavior changes:** <what callers will notice, or none>

**Trade-offs:** <cost, limits, and what stays broken>

**Test**
```python
<complete test for the worst symptom>
```
Before the fix: <fails how>. After: <passes>.

**Checked:** <tests, linters and type checkers run with this fix>

**Verifier note:** <what was rerun, and what changed from the first version>

## Combined fix
<Only if findings change the same code. Otherwise "Not needed".>

## Minor
- <package.module>-M1: <problem, and evidence>

## Mutations
<total> tried, <n> caught, <n> survived.

Caught: <line and change, separated by semicolons>

| Line | Survived change | Outcome |
|---|---|---|
| <n> | <change> | finding <ID>, minor <ID>, equivalent: <why>, or accepted: <why> |

## Considered and kept
- **<choice>:** <why it is right>

## Unproven
- **<concern>:** <what would settle it>