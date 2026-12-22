---
name: icollect-skills
description: >
  Lifecycle of iCollect skills: proposing, creating, and updating skills
  (SKILL.md, references, scripts), and deciding whether a rule belongs in
  `CLAUDE.md` or a skill. Use when deciding whether something should be a
  skill, when writing or revising a skill or its script, when a skill may
  be wrong, stale, or in conflict, or when a code change may have outdated
  a standard.
---

# iCollect Skills

Standards live in hot-loadable skills. This skill governs how skills are
proposed, created, and updated, and the standards a skill itself must
meet.

## Scope

- **Owns:** the lifecycle of skills, their references and scripts, and
  the standards a skill itself must meet.
- **Also decides:** whether a rule belongs in `CLAUDE.md` or in a skill.
  See **Placement**.
- **Does not own:** the content of any individual skill. Each skill owns
  its own topic.
- **Does not own:** the content of `CLAUDE.md`. This skill routes a rule
  to it; it never governs what is already there.

## Workflow

**Propose → Create → Update**, repeated for the life of the skill. Never
skip a stage. Never pass a gate without owner approval. **Authority** and
**Evidence** apply at every stage. Scripts follow the same process.

| Stage   | Entry                                          | Owner approval          | Exit                                                      |
|---------|------------------------------------------------|-------------------------|-----------------------------------------------------------|
| Propose | A reason to propose a skill or an update       | Approves the proposal   | A proposal in chat, then stop                             |
| Create  | An approved proposal and a request to write it | Says to write the file  | The complete skill, verified, and what was left out       |
| Update  | A reason to update or retire a skill           | Approves the findings   | Findings; once approved, the revised skill or retirement  |

## Anatomy

| Part          | Answers                                       | Loads when                                     |
|---------------|-----------------------------------------------|------------------------------------------------|
| Frontmatter   | When does this skill apply?                   | Always listed; decides whether the skill loads |
| `SKILL.md`    | What is the standard, and how do I apply it?  | The description matches the task               |
| `references/` | How do I do X correctly?                      | The task touches X, via the References table   |
| `scripts/`    | Does this code meet the standard? Where is Y? | The workflow or validation calls for it        |

### Frontmatter

| Field           | Rule
|-----------------|-----
| **name**        | Lowercase kebab-case, at most 64 characters, without "claude" or "anthropic". A prefix is not required.
| **description** | The trigger: what the skill covers and when a task needs it, in a few lines. The skill triggers on its own, so the description never names another skill.

### Core Skill (`SKILL.md`)

| Section        | Contents                                                                                           | Included
|----------------|----------------------------------------------------------------------------------------------------|---------
| **Scope**      | What this skill owns and does not own, stated as topics, and the surfaces it governs.              | Always
| **Workflow**   | The steps that turn the standard into action.                                                      | Always
| **Concepts**   | The rules every task of this kind needs, each with its reason in a line. Add Precedence where rules can collide. Name each section by topic. | Always
| **References** | A table mapping each task to the reference that covers it.                                         | If the skill has references
| **Scripts**    | What each script checks and how to run it.                                                         | If the skill has scripts
| **Validation** | A checklist of judgment items only; scripts cover the rest.                                        | Always

Headings are topic labels (Workflow, Coverage, Mechanics), never
sentences. A skill may add topic sections of its own.

### Reference Files (`references/`)

| Rule             | Details
|------------------|--------
| **Single topic** | One file per sub-topic, organized by the standard it defines (Standard for A, Standard for B).
| **Need-to-know** | A task that does not touch the sub-topic never opens it.
| **Question-led** | Each file opens with the questions it answers, not a trigger sentence.
| **Depth**        | Longer rationale and worked examples live here, not in `SKILL.md`.
| **Linked**       | Every reference is listed in the References table of `SKILL.md`. A reference nothing points to never loads.
| **Standalone**   | A reference doesn't depend on another reference. If two always load together, merge them.

## Principles

| Principle      | Rule
|----------------|-----
| **Static**     | No counts, current usage, or file lists, and no history or project state ("an earlier version did X"). Nothing changes when the code changes. Handle leftovers with one rule: convert them when editing that file.
| **Normative**  | State the standard to follow, never the one currently followed. The codebase may be wrong.
| **Standalone** | A skill never names or depends on another skill, in its description or its body. Related skills load together because each description matches the task, such as a docstring skill and a writing skill both loading for one docstring. State a boundary as a topic or a surface, never as a name.
| **Collisions** | Where two loaded skills claim the same text, the narrower surface wins. Each skill states its surfaces in its **Scope**, so the boundary holds without either naming the other.
| **Minimal**    | Only what every task of the skill needs stays in `SKILL.md`. See **Placement**.
| **Concise**    | One rule, one place. Short rules and tables over prose. `SKILL.md` stays under 500 lines unless more is required. References have no line limit but stay concise.
| **Checkable**  | A reviewer can point at real text or code and say whether it passes. Define any subjective term, or cut the rule.
| **Traceable**  | Every rule traces to an owner decision or verified deliberate practice. The evidence stays in the proposal, never in the skill.

## Placement

A rule lives in one place. Standards are defined in skills, which load
when needed. `CLAUDE.md` never holds a topic standard.

| Content                                                                                          | Lives in
|--------------------------------------------------------------------------------------------------|---------
| Generic rules for any task in the codebase, such as goal-driven execution, simplicity first, and thinking before coding | `CLAUDE.md`
| Project facts: what the project is, and the commands that test, run, lint, and build it          | `CLAUDE.md`
| Workflow constraints: commit message form, branch naming, and a rule recorded to stop a recurring mistake | `CLAUDE.md`
| The map: the codebase directory tree, and which rules and skills govern which area               | `CLAUDE.md`
| A standard for one topic that every task of that topic needs                                     | `SKILL.md` of that skill
| A rule only a sub-topic needs                                                                    | A reference of that skill
| A deterministic check or lookup                                                                  | A script of that skill

A rule is generic only if it applies to every task, whatever the topic.
A rule that applies to one topic, however broadly, is a skill.

## Authority

| Rule                | Details
|---------------------|--------
| **Order**           | Owner instruction > `CLAUDE.md` > skill > code.
| **Source of truth** | A standard is defined only in a skill.
| **Read-only**       | Never modify source code. Output goes in chat unless the owner says to write a file.

## Evidence

| Rule                    | Details
|-------------------------|--------
| **Code is evidence**    | It shows current practice, never intent.
| **No invention**        | If no rule exists and the code does not settle it, say so.
| **Conflicts**           | Never pick a winner between conflicting standards. Surface both sides with their evidence as an owner decision. Majority patterns, newest patterns, and "the obvious Python answer" do not settle it.
| **Evidence vs verdict** | State what the repo contains (file:line, counts), then what you conclude, as two separate things. Only the resulting rule enters the skill.
| **No noise**            | Temporary details, one-off fixes, migration leftovers, and accidental patterns are not conventions.
| **No generic guidance** | Only where iCollect deliberately differs from or narrows the default.

## References

| Task                                                           | Read
|----------------------------------------------------------------|-----
| Deciding whether something should be a skill, or proposing one | `references/skill-proposing.md`
| Writing an approved skill                                      | `references/skill-creating.md`
| Auditing, revising, or retiring a skill                        | `references/skill-updating.md`
| Proposing, writing, or changing a script                       | `references/skill-scripting.md`

## Validation

- [ ] Each rule is topical rather than generic, and sits where **Placement** assigns it.
- [ ] Every pattern behind a rule is a convention, not noise or a one-off.
- [ ] No name, heading, description, or rule names another skill.
- [ ] Every subjective term is defined, or the rule is cut.
- [ ] Owner approval was given at each gate before the work advanced.
- [ ] Every path resolves, and the description triggers on sample prompts
      but not on near misses.
- [ ] Unresolved conflicts are left out, not encoded as rules.
- [ ] A scope change updated the description.
- [ ] Any script follows `references/skill-scripting.md`.