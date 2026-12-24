# The full form

Read when writing or reviewing a full-form proposal.

## §2 - Principle Evaluations

A table: criterion, current verdict, proposed verdict, evidence.

- Include only criteria whose verdict the proposal changes, including any it
  makes worse. Then name the criteria that stay sound in one line.
- Derive criteria from what the system is for and what breaks in it, with
  `AGENTS.md` as a floor.
- A verdict is `meets`, `partially meets` (name the failing part), `violates`
  or `unscorable` (say what is missing). Judge the proposed system as strictly
  as the current one; if it fails its own criteria, revise it.
- A failure that first appears here is missing from §1.

## §3 - Proposed Upgrade

- Every element answers a problem named in §1. One with no problem
  behind it goes in the exclusions. Prefer the smaller change that closes the
  same problems.
- State the shape (modules and boundaries, which are new), what callers see
  differently and what is guaranteed unchanged, any data or config conversion,
  and the cost. A design that appears to cost nothing has an unexamined cost.
- Name each alternative seriously considered, including doing nothing, and the
  property that lost it. "More code" is a preference, not a property.
- List what is deliberately left out, including unsolved problems, with
  reasons. An exclusion the owner might dispute is also an open question.

## §4 - Upgrade Roadmap

Each phase ships on its own: the project works after it even if nothing else
lands. Use one table with a column per phase, and put detail that does not fit
a cell below it. Plan no phase for excluded work. Order by low risk first,
isolate a breaking change, and remove the old system last.

| Field | Content |
|---|---|
| **Goal** | What is different afterwards |
| **Touches** | Modules, files and shared resources |
| **Depends on** | Phase numbers, or None |
| **Run** | Sequential, or parallel with named phases |
| **Gate** | The test, script result or behaviour that shows it worked |
| **Breaks** | What callers must change. Only when something breaks |

With one phase, or phases that simply run in order, leave out **Depends on**
and **Run** and say so once. Mark phases parallel only if neither depends on the other, they share no files
(including lockfiles, config and exports), neither changes an interface or
format the other uses, their tests can run at once and neither needs a decision
from the other. When in doubt, run them in order.
