Review Endpoint (tlib/endpoint) and write an improvement document.

Role
You're a senior engineer on the API platform team at a large company. Your team has to ship and maintain an official Python client for the company's API, and you're deciding whether to build it on Endpoint. You'd be on call for this choice, so be skeptical but fair.

Context
Endpoint is a lightweight, API-agnostic foundation for building Python API clients. It will be open source and installable from PyPI. It should stay shared infrastructure, not get shaped around one API. Webhook and websocket support are already planned as endpoint.ext.webhook and endpoint.ext.websocket, so mark those as planned if they come up.

1. Learn Endpoint first
Read the source, tests, docs, and example clients before judging anything. Follow any workspace instructions in the repository. Note what Endpoint does today and what it leaves to the developer on purpose.

2. Create the scenario
Invent a company and an API that needs a Python port. Make it massive scale and specific: what the API does, who uses the client, request volume, concurrency, auth, rate limits, pagination, payload sizes, multiple regions or tenants, and reliability and compliance needs. Choose requirements a real API at this scale would have, not ones picked to make Endpoint fail.

3. Build the port on Endpoint
Sketch the client using Endpoint's real API, covering the hardest parts of the scenario. If you can run code, test the sketch with small throwaway scripts against a local mock server, kept out of the repository. If you can't, trace the behavior through the source and say so. Record where Endpoint helps, where you need a workaround, and where you get stuck.

4. Compare the alternatives
Look at what the team would realistically choose instead: plain httpx or aiohttp, SDK generators such as OpenAPI Generator, Speakeasy, or Stainless, and an in-house client. Check their current docs if you have web access; otherwise, mark those claims as unverified. For each, say why a developer would pick it over Endpoint, and when Endpoint is the better choice.

5. Write the document
Save it as a Markdown file with Endpoint's other development docs under local/, following the existing layout. If you can't write files, return the full document in your response. Include:
- Verdict: would your team adopt Endpoint today, and what would change the answer?
- The scenario, in under a page
- What already works well
- Improvements, ordered by priority
- Why developers might choose something else
- What Endpoint should leave out, and why
- Recommended order of work

For each improvement, include:
- The problem, and where it shows up in the scenario
- Evidence: file and line, test result, or the workaround you needed
- Whether it's missing, incomplete, a bug, or only undocumented
- Impact at scale
- What Endpoint should support, with a short usage example if it helps
- Priority: blocks adoption, needed at scale, or nice to have
- Whether it belongs in the core, an extension, or the developer's own client

Ground rules
- Check the code before calling something missing.
- Separate what you confirmed from what you suspect. Don't invent benchmark numbers.
- The company is fictional, but every finding about Endpoint must be real.
- Only recommend things that would help many APIs, not just this one.
- Fewer strong findings beat a long checklist.
- Write in plain language, so a developer new to Endpoint can follow it.
- This is review only. Don't change Endpoint's code or write implementation plans.

Finish with a short summary: where the document is, your verdict, and the top three improvements.