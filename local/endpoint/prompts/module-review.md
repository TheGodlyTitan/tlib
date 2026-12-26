---
note: legacy - No longer works as the skill intends
---
# Module review: one report per module

Package: `endpoint/src/endpoint`
Output: `local/endpoint/tasks/NNN-module-review.md`

Review every module on its own, prove each finding, then combine the confirmed
ones into one plan. Do not change any source code or tests in this run.

## 1. Prepare (orchestrator)
1. Read the project instructions, standards, and known, planned or rejected
   work.
2. Run the tests, type checks and linter. Record the results.
3. List every module in `progress.md` with its line count, what imports it,
   and a status. Skip generated files and `__init__.py` files that only
   re-export names.
4. **Trial:** pick three modules: one small, one central, one complex.
   **Full:** take every module not yet marked done.

## 2. Review (one or two fresh agents per directory)
Give one agent all the modules of a directory. Split a large directory, over
about 1,000 lines, between two. Run at most three at a time, on a mid-tier
model. Give each agent its module paths, the standards, the known-work list and
this section. It writes one report per module and saves each as it is finished.
A problem in another module of its own group is a finding there, not an
Elsewhere entry.

Read the whole module, its tests, and the code that calls it. Read other
modules only to check a specific question. Review the module as a whole, then
each class and function:

- **Correctness:** wrong results, edge cases, unhandled or misleading errors
- **Contract:** do the name, types, docstring and behavior agree?
- **Boundaries:** does the code belong here? Does it know too much about
  other modules?
- **Naming:** would a new reader guess right? Suggest a rename only if the
  current name misleads.
- **Simplicity:** repeated, dead or needlessly complex code
- **Performance:** only where it matters on a path that runs often
- **Tests:** important behavior that nothing checks

### Proof
Every finding needs evidence that fits its type:

- **Bug:** a short script or test, run outside the source tree, with its real
  output
- **Python or library behavior:** official documentation for the version we
  support, or a script that shows it
- **Design or naming:** the actual callers or code that suffer from it
- **Performance:** a measurement
- **Test:** a mutation of the module that the existing tests do not catch

Before keeping a finding, look for the reason the code is written that way:
callers, tests, comments, history. Drop it if the reason holds. If you cannot
prove it, list it under Unproven, not as a finding.

Do not report style the linter handles, personal taste, or known work. There is
no target number. "No changes needed" is a good result.

### Testing a fix
Test each fix alone and name any finding it depends on. Compare old and new
output on odd inputs that work today, and list every difference under
Trade-off. "None" must say what was checked. Measure before and after on a path
that runs often. Medium or high severity needs a real caller, an example or a
named API that would meet the problem.

### Problems in another module
If you find a problem in another module, record it under Elsewhere with its
evidence. Do not turn it into a finding of your own. The orchestrator collects
these entries in `elsewhere.md`, and the agent that reviews that module settles
the ones already there.

### One change, one finding
Each code change belongs to one finding. If another finding needs the same
change, it names the owner's ID under Fix and does not repeat the code.

### Mutations
List every mutation you tried, caught or not. One that survived needs a finding
or a reason why it does not matter.

Write `modules/<module>.md`:

    # <module>
    Verdict: sound | minor changes | needs work

    ## <module>-01: Short title
    - Where:     symbol and line
    - Type:      bug | contract | boundary | naming | simplicity |
                 performance | test
    - Severity:  high | medium | low
    - Problem:   what happens, and who it affects
    - Evidence:  script and output, documentation link, or callers
    - Fix:       the smallest change that solves it, with code
    - Trade-off: what it costs or could break, including the public API
    - Test:      what would catch it

    ## Elsewhere
    ### <module>-E1: Short title
    - Module:    the module that has the problem
    - Problem:   what happens, and who it affects
    - Evidence:  as for a finding

    ## Mutations
    | # | Line | Change | Tests run | Result | Finding or reason |

    ## Considered and kept
    Choices that look questionable but are right, with the reason.

    ## Unproven
    Concerns you could not confirm, and what would settle them.

Reply to the orchestrator with only the verdict and the finding IDs.

## 3. Verify (fresh agent)
Use one agent for each batch of about five module reports. It did not write
them, and its job is to prove the findings wrong. Rerun the evidence, check the
sources, and test each proposed fix in a scratch copy.

Mark each finding `confirmed`, `revised` or `rejected`, with one line saying
why. Check each Elsewhere entry the same way, and rerun every mutation that
survived. Check that no code change appears in two findings. Update
`progress.md` and `elsewhere.md` after each batch.

**Trial: stop here.** Report the findings, how many were rejected, the tokens
used if you can see them, and an estimate for the full run. Suggest changes to
these instructions. Wait for my approval.

## 4. Combine (orchestrator)
When every module is done, write `NNN-module-review.md` from the confirmed and revised
findings only:

1. Resolve every entry in `elsewhere.md`: covered by a finding (give its ID),
   made into a finding, or rejected with a reason. None may stay open.
2. Merge duplicates. Where several modules share a cause, propose one fix, owned
   by one finding.
3. Resolve fixes that conflict, and say which you chose and why.
4. List anything that changes the public API or a design separately. Each
   needs my decision.
5. Group the rest into phases that each leave the tests passing: bugs first,
   with their tests, then contracts and boundaries, then simplification and
   naming.
6. For each phase, give the finding IDs, files touched, dependencies, checks,
   and the lowest model tier that can do it. Phases may run in parallel only
   if they share no files and neither depends on the other.

Every confirmed or revised finding must appear in a phase, in the decisions
list, or as deferred with a reason.

## Report
- Modules reviewed, and any skipped
- Findings by severity, and how many were rejected
- Elsewhere entries, and how each was resolved
- The most important problems, in plain words
- Decisions you need from me
- The phases, in order

Stop there. Do not start fixing anything.