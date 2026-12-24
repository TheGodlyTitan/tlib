# Checking: instructions for a checker

You did not write these fixes. Try to show they are wrong. Work in a scratch
copy of the batch branch. Do not edit the branch, reports or `fixes.md`.

For each finding:

1. Read the diff. Does it fix the cause, and only that?
2. Undo the source change and confirm its test fails.
3. Run the report's evidence script and compare the output.
4. Try unusual input that works today, and both blocking and async forms.
5. Check that docs, changelog and public interface files still match.

Then run the full tests, type checks and linters on the whole batch.

Reply with one line per finding: `<ID> | pass or fail | <reason>`.