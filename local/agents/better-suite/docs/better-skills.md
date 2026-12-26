# Better Skills

Better Skills designs, packages, evaluates, and maintains installable skills. Load it for a new skill or a proposed behavioral change to a skill. It helps the maintainer turn a demonstrated problem into a narrow trigger, testable instructions, and an approved package change.

## Case, scope, and trigger

A description can capture prompts that belong to another skill, and a package can reference files it does not ship. Better Skills owns the package lifecycle and evaluation. Load for packaging, triggers, behavior, or migration. Any front-matter `description` edit is a trigger change. Use Reviewing for defect inspection and Writing for general prose edits outside trigger descriptions. Retrospection supplies lessons and Verification checks package or behavior criteria.

Absorb portable `agent-skills` practices and validators after behavioral parity. Reuse tests where they apply. Maintenance includes host packaging changes and evaluations of trigger behavior on both hosts. The existing skill already covers much of this proposal. A separate suite implementation earns its cost by removing repository assumptions and making shared contracts, trigger tests, and migration independently reproducible.

## Workflow and components

1. **Agent** starts from the proposed behavior, evidence, and instruction owner. Check duplicate ownership and reproduce the failure against the incumbent when possible. **Owner** authorizes material behavior or lifecycle changes.
2. **Agent** scopes the entry point, references, and scripts. Use supplied package or project prose guidance. In its absence, use clear instructions that preserve behavior, conditions, and exact literals. Check portability by inspecting hardcoded usernames, machine paths, project names and commands, and possible secrets. Use the [required package excerpt list](../MAP.md#required-package-excerpts) as a suite build input. For other packages, identify required excerpts from the package's runtime steps. Installed instructions link only to packaged resources for runtime steps.
3. **Code and agent** check structure for typos, reachable links and affected behavior for reference edits, and routing for description edits. Use fresh sessions to test expected leads, near misses, and prompts needing no skill. For suite evaluation, use the [loading table](../MAP.md#loading) and [cutover policy](../MAP.md#active-workspace-skills). Test suite-installed routing and standalone behavior. Set trial counts and thresholds by host in advance. Report trigger results by host and fixture, and record outcomes and overhead against equivalent baselines. Migrations test known failures on both intended hosts and mark unavailable hosts uncovered. For standalone migration, use the owner's cutover criteria.
4. **Agent** keeps one build record with the exact tested package revision or artifact. Check for missing excerpts and compare each copy with its canonical owner, section, and source revision. At cutover, confirm the installed artifact matches the tested one. Report limitations through Verification or directly from package observations. Keep one trigger active and the incumbent restorable during the trial. On approved rollback, disable the replacement before re-enabling the incumbent.

The future `SKILL.md` carries this workflow. Load `references/packaging.md` for packaging or migration decisions, covering entry point, local resources, runtime declarations, and discovery on the intended host. Load `references/evaluation.md` for a new trigger, changed workflow, or migration acceptance. It covers positive and near-miss fixtures, equivalent baselines, and observations from each supported host. Verify actual host discovery separately. The core is a local package and test workflow and does not need a plugin, host install privileges, or an evaluation API. With no other skills installed, the agent uses the owner’s criteria and package observations directly. Optional exchanges live in the [map](../MAP.md#relationships).

Use `scripts/check_package.py PACKAGE [--suite]` with Python 3.11+ and PyYAML’s safe loader. Parse the root `SKILL.md` front matter as a mapping with nonempty `name` matching the directory and nonempty `description`. `--suite` adds the lowercase `better-<word>` rule. Traverse reachable Markdown and resolve local links and literal inline paths under `scripts/`, `references/`, or `assets/`. Exclude examples, placeholders, remote and fragment-only links. Resolve symlinks inside the package. Missing, unreadable, malformed, or escaped resources are findings. Warn on unreachable runtime resources, excluding tests and designated assets. Never execute or install bundled content. Return JSON `findings` by path and location under the [suite CLI convention](../MAP.md#shared-formats). Warnings alone exit `0`. Inspect manually if dependencies are unavailable.

## End-to-end example

Retrospection reports that a worker-local result closed an integration gate. The maintainer reproduces it against the existing Better Planning package before proposing a narrow change. After approval, Writing clarifies the instruction and Reviewing checks the affected trigger. The maintainer validates packaging and reruns worker-local and combined-target fixtures. The build record binds the candidate, canonical excerpt revisions, and fixture outcomes. Retrospection receives the before/after observations. Cutover checks that the tested artifact is the installed one and keeps the incumbent restorable.

## Success criteria

- Fixtures catch malformed front matter, escaped paths, missing inline resources, and genuinely unreachable runtime resources without flagging reachable nested files or running content.
- Repeated fresh sessions meet predeclared routing thresholds both alone and with sibling skills. Structure alone cannot pass behavior.
- The build record catches a missing required excerpt, a stale excerpt, or a mismatched installed artifact. A standalone evaluation can use supplied package criteria and prompts without the map. The incumbent remains restorable and uncovered hosts cannot silently count toward parity.

## Owner decision

**What constitutes migration parity?** Require structural checks and representative positive, near-miss, standalone, and known-failure behavior on both intended hosts before retiring overlapping workspace instructions.
