Create a code-placement skill from the accepted proposal at `.local/v5/code-placement/upgrade-proposal.md` and my decisions on its open questions: <paste the decisions, or the path to them>.

Use the skill-creator skill. Requirements:
- Project-agnostic: the rules use placeholders (`<root>`, `<shared>`, `<feature>`), and scrydex appears only in clearly labelled examples. The skill tells the agent to find the project's real layout in its docs (architecture.md, CLAUDE.md), and to ask if it isn't recorded. Never guess which folders are features.
- Content: the accepted rules (the Rules section as I accepted it, not the original code-placement.md), the decision tree, and which decisions need judgement (shared vs per-domain duplicates, module vs folder).
- Scripts: copy `.local/v5/code-placement/scripts/` scripts into `scripts/`. Adapt them only if a hard-coded value slipped through, and rerun them on scrydex afterwards to show the output didn't change.
- Trigger (description): creating a new module, class, enum or model; moving or deleting files; reviewing where code was put.
- Cross-reference the import-organizing skill for import direction and domain isolation, rather than repeating those rules.

When the skill is done, start one fresh subagent to review it: it must be project-agnostic, consistent with the accepted rules, and its scripts must run cleanly on scrydex. Report the skill's file list and the reviewer's findings.