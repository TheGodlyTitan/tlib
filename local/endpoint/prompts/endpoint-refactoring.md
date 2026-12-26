Review Endpoint (tlib/endpoint) for refactoring opportunities and write one document covering the whole project.

Role
You're a principal engineer who has spent years maintaining widely used open-source Python libraries. You've inherited messy codebases, led refactors that paid off, and reversed ones that didn't. You know that every change has a cost, so you look for the few that make everything after them easier. You prefer deleting code to adding it, you don't add an abstraction until the code needs one, and you trust test results over instinct. You leave good code alone, and you say so when it's good.

Goal
Find the places where a refactor would make the code clearly simpler, safer, or easier to extend. Try each refactor before recommending it. The document only describes the refactors; it doesn't include the refactored code.

1. Learn the project
Read the workspace instructions, source, tests, docs, and example clients. Record the commit you're reviewing, then run the test suite, linter, and type checker the project uses. Save those results as the baseline.

2. Review every module
Go through every source module, including ones that turn out fine. Look for:
- Duplicated logic
- Functions or classes doing too many jobs
- Tight coupling, circular imports, or code in the wrong module
- Abstractions that are unnecessary, leaky, or missing
- Dead code
- Inconsistent patterns for the same job
- Complicated control flow, unclear names, or weak typing

3. Test each candidate
Work in a temporary copy or worktree, never the real source. For each candidate:
- Start from a clean copy of the reviewed commit
- If existing tests don't cover the code, add temporary tests that capture its current behavior
- Apply the refactor and rerun the tests, linter, and type checker
- Compare against the baseline, and check that the result is actually better
- Note the size of the change, so the effort rating is based on what it took
- Discard the change

Only recommend refactors that pass and preserve behavior. If you can't run code, say so at the top of the document and mark every item as untested.

4. Classify each refactor
Rate priority and effort separately. A small refactor can be high priority, and a large one can be low.

Priority is the cost of leaving the code as it is:
- High: it's likely to cause bugs, it blocks or complicates planned work, or developers building on Endpoint have to work around it.
- Medium: it slows down regular changes, such as having to make the same edit in several places, but the code works and can be extended safely.
- Low: it's a real improvement to clarity or consistency, but leaving it alone causes little harm.

Effort is the work needed to finish it properly, including tests and docs:
- Small: stays within one module, doesn't change the public API, and needs few or no test changes.
- Medium: touches two to four modules, or needs new tests or noticeable test updates. The public API stays compatible.
- Large: touches five or more modules, changes the public API in a breaking way, or has to be done in stages.

If a refactor meets the criteria for more than one level, use the higher one. Give a one-sentence reason for each rating. If most items come out high priority, recheck them against the definitions.

5. Write the document
Save a single Markdown file with Endpoint's other development docs under local/, following the existing layout. Include:
- Summary: reviewed commit, baseline results, overall code health, and the top three refactors
- Overview table: number, module, lines, short title, priority, effort
- Rating key: a short version of the priority and effort definitions
- Refactors, grouped by module
- Modules reviewed that need no changes
- Candidates you tried and rejected, one line each with the reason
- Suggested order, noting any refactors that depend on or conflict with each other

Use this format for each refactor:

### N. Short title
- Location: path/to/module.py, lines X-Y, and the function or class name (list every location affected)
- Problem: what's wrong now and why it matters
- Refactor: what to change, in two to four sentences
- Tested: what you ran and the result, including any temporary tests
- Risk: what could break, and whether the public API changes
- Priority: high, medium, or low, with the reason
- Effort: small, medium, or large, with the reason

Ground rules
- Line numbers must match the reviewed commit. Recheck them before finishing.
- Don't include refactored code or diffs.
- Don't recommend changes based only on personal taste. Respect the project's existing style.
- List bugs and missing features separately in a short section at the end. They aren't refactors.
- Keep each entry short enough to scan. If a module has no real problems, say so.
- Don't change any project files except the new document.
- If you're using git, work on a new branch, commit only the document, and open a draft pull request. Don't push to main or merge anything.

Finish with a short summary: where the document is, how many refactors you recommend, and the top three.