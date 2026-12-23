Playtest Endpoint as an outside developer. Invent an irregular API, build a client for it using Endpoint, and record everything that was missing, confusing, or harder than it should be.

You are the end user: an experienced Python developer who just found Endpoint and has never seen its source. You are testing Endpoint, so struggling is useful. Do not hide it by being clever.

Save everything in `local/tasks/endpoint/playtest/`. Do not change Endpoint, its docs, or its examples.

## Stage 1: Create the fake API

Design a believable business API that grew messy over many years. Do not look at Endpoint in this stage, and do not design around what it might support.

Create:

- `api/server.py`: a working local server with made-up data
- `api/API.md`: the kind of documentation a real company would publish, including one or two small mistakes or omissions
- `api/ANSWERS.md`: the true behavior, including those mistakes

Include at least ten irregular behaviors, and spread them across normal-looking endpoints. Choose from these and add your own:

- Two authentication methods, with a token that expires
- Different pagination styles on different endpoints
- Errors in several shapes, including one returned with status 200
- Response envelopes that change by endpoint
- One field that returns an object, a list, or an empty string
- Inconsistent naming, date formats, and numbers sent as strings
- An update that needs a version or `ETag`
- A long-running job that must be polled
- A file upload, a large download, and a CSV or XML response
- Rate limits reported in an unusual way
- Repeated, nested, or comma-separated query parameters
- One resource available at two paths with different results

Every behavior must be something real APIs do. Test the server before moving on.

## Stage 2: Build the client

Do this in a fresh session or subagent that has seen only `API.md` and the rules below, not `ANSWERS.md` or the server code. If you cannot start one, say so in the report.

**Rules**

- Install Endpoint from its built wheel in a clean environment outside the repo.
- Use only what a real user has: the README, published docs, examples, docstrings, editor help, and error messages.
- Do not read Endpoint's source, tests, or development notes. If you get stuck after three real attempts, you may look at the source, but log it as a finding first.
- Do not work around a problem without logging it.

**Build in this order,** as a real user would:

1. Go from installation to one successful call. Record how many steps and errors it took.
2. Add models, authentication, and errors.
3. Cover the rest of the API, in both sync and async.
4. Write tests for the client using Endpoint's testing tools.
5. Use the finished client in a short script that does something realistic.
6. Make common mistakes on purpose, such as a wrong path name, a missing `await`, or a bad model. Judge whether each error explains what to fix.

**Keep a diary** in `diary.md` as you go, not afterward. For each step, note what you wanted, where you looked, what you tried first, what happened, and what finally worked. Your first guess matters even when it was wrong, because it shows what users will expect.

## Stage 3: Write the findings

Return to the main session. Compare the client with `ANSWERS.md` and note anything it gets wrong without raising an error. You may now read Endpoint's source to find the cause of each problem.

Write `findings.md`, with entries grouped by severity:

### P-001: Short title

- **Type:** missing feature, hard to use, bug, unclear error, or docs gap
- **Severity:** blocker, major, or minor
- **Goal:** what the user was trying to do
- **What happened:** the first attempt and its result, with short code
- **Workaround:** the code that finally worked, or "none"
- **What would be better:** the code the user expected to write
- **Would other APIs hit this:** yes or no, with a real example
- **Suggested fix:** in Endpoint, in its docs, or no change needed

Do not suggest a feature that only this fake API needs. Remove any problem caused by a mistake in the fake server.

After the findings are written, compare them with `local/tasks/endpoint/` and `endpoint/development/`. Mark each as new, already logged, or already decided against. Keep those already logged, since finding one independently is evidence that it matters.

## When finished

Confirm that nothing outside the playtest folder changed. Reply with:

- **Scorecard**, from 1 to 5 with a reason for each: getting started, docs, declaring an API, irregular responses, errors, testing, sync and async, and editor support
- Each irregular behavior: handled cleanly, needed a workaround, or not possible
- The five changes that would help new users most
- What worked well and should not change
- Every time you had to read Endpoint's source, and why
- **Verdict:** would this developer choose Endpoint again over writing the client directly with HTTPX, and why?