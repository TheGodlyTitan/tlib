# Better Writing

## Overview

A project- and programming-language-agnostic skill that improves AI-generated prose by removing unnecessary filler, repetitive structures, and inflated vocabulary. It enforces clear, precise, natural writing suited to the intended reader and purpose.

The skill has three distinct boundaries:

- **Universal writing standards** determine how prose should be written.
- **Writing profiles** determine how to communicate a particular intent.
- **Specialized skills** determine what an artifact should contain and how it should be organized.

The skill improves writing without changing its meaning, introducing unsupported claims, or taking ownership of artifact-specific structure.

## Design Principles

- Separate deterministic checks from editorial judgment. Delegate mechanical checks to reusable scripts; let the agent handle decisions that require context.
- Keep rules project- and programming-language-agnostic.
- Maintain a single source of truth for each standard. Writing profiles extend universal standards rather than duplicate them.
- Load references on demand based on the writing task.
- Prioritize accuracy and clarity over style. Preserve necessary terminology, legitimate uncertainty, and required syntax.
- Apply standards to new or revised prose. Do not rewrite unrelated content.

## Directory Structure

```text
better-writing/
├── SKILL.md
├── scripts/
│   ├── check_prose.py
│   ├── check_punctuation.py
│   ├── check_vocabulary.py
│   └── tests/
│       ├── test_prose.py
│       ├── test_punctuation.py
│       └── test_vocabulary.py
└── references/
    ├── standards/
    │   ├── general-writing.md
    │   ├── punctuation.md
    │   ├── sentence-structure.md
    │   ├── structural-tells.md
    │   └── banned-vocabulary.json
    └── profiles/
        ├── technical-writing.md
        ├── instructional-writing.md
        ├── expository-writing.md
        ├── analytical-writing.md
        ├── persuasive-writing.md
        ├── argumentative-writing.md
        ├── conversational-writing.md
        └── transactional-writing.md
```

## Component Responsibilities

### SKILL.md

The entry point and workflow controller. Defines when to invoke the skill, how to classify a writing task, which references to load, when to run scripts, how to resolve findings, and how to verify completion. It should not duplicate the contents of reference files.

### Scripts

| Script | Responsibility |
| --- | --- |
| `check_prose.py` | Execute the applicable checks and aggregate their results. |
| `check_punctuation.py` | Detect prohibited punctuation, including em dashes and possible substitutes, with rules appropriate to the writing surface. |
| `check_vocabulary.py` | Detect configured banned words, phrases, and filler using the canonical vocabulary list. |
| `scripts/tests/` | Verify detection, valid usage, boundaries, false positives, output contracts, and error handling. Run when the checker or its configuration changes, not during every writing task. |

Scripts must accept selected prose, return machine-readable findings with locations, distinguish violations from context-sensitive candidates, and never modify the source automatically. A single entry point orchestrates independently testable checks.

### Universal Standards

| Reference | Responsibility |
| --- | --- |
| `general-writing.md` | Accuracy, clarity, concision, specificity, audience awareness, and preservation of meaning. |
| `punctuation.md` | Em dash prohibition, other punctuation rules, and legitimate exceptions for syntax and quotations. |
| `sentence-structure.md` | Sentence length, active voice, tense, direct verbs, nominalizations, and honest uncertainty. |
| `structural-tells.md` | Repetitive formatting, formulaic contrasts, excessive lists of three, decorative participle clauses, throat-clearing, and redundant conclusions. |
| `banned-vocabulary.json` | Canonical machine-readable list of prohibited or discouraged terms, phrases, variants, and suggested alternatives. |

### Writing Profiles

| Profile | Purpose |
| --- | --- |
| Technical | Describe behavior, interfaces, constraints, and technical concepts precisely. |
| Instructional | Guide the reader through actions and verification. |
| Expository | Explain a subject clearly using relevant definitions and examples. |
| Analytical | Examine evidence, compare findings, state assumptions, and explain limitations. |
| Persuasive | Present a supported recommendation suited to the reader's needs. |
| Argumentative | Defend a position through reasoning, alternatives, and counterarguments. |
| Conversational | Communicate directly and naturally in an appropriate register. |
| Transactional | Communicate an action, event, status, failure, or required response. |

Profiles are selected by communicative intent, not file extension or project type. A document may use multiple profiles across sections.

## Skill Workflow

| Step | Executor | Action |
| --- | --- | --- |
| 1. Classify the task | Agent | Identify the purpose, audience, writing surface, and primary profile. Distinguish new writing from revision. |
| 2. Load applicable standards | Agent | Load universal standards, relevant profiles, and any applicable specialized skill. |
| 3. Write or revise | Agent | Produce the prose according to the selected standards while respecting the task's scope and facts. |
| 4. Run deterministic checks | Code | Check the selected prose against punctuation and vocabulary rules. Return all findings. |
| 5. Review and resolve | Agent | Correct actual violations, preserve justified exceptions, and review clarity, tone, structure, and accuracy. |
| 6. Verify corrections | Code | Re-run the checker after revisions. Return any remaining findings. |
| 7. Confirm completion | Agent | Verify that all required checks ran successfully, actual violations are resolved, and editorial requirements are met. Repeat steps 5-6 if needed. |
| Conditional escalation | Owner | Decide unresolved policy conflicts or exceptions requiring approval before completion. |

The agent selects relevant prose before invoking the checker. Exclude required literal syntax, identifiers, exact quotations, and unrelated material. Do not assume that a script can reliably extract prose from every source format.

## Profile Structure

Each writing profile should follow a common structure:

```markdown
# <Writing Profile>

## Purpose

## When to Use

## Audience

## Tone and Register

## Writing Principles

## Structural Conventions

## Common Mistakes

## Before and After Examples

## Verification Checklist
```

A profile defines its own intent, reader expectations, organization, and editorial criteria. It does not repeat universal standards or override artifact-specific requirements. Its checklist covers only profile-specific judgments that are not already handled by universal rules or scripts.

## Rule Precedence

1. Accuracy, factual meaning, and required syntax.
2. Explicit owner requirements and applicable artifact-specific contracts.
3. Clarity for the intended reader.
4. Universal writing standards.
5. Selected writing-profile conventions.
6. Consistency with surrounding prose.

When two requirements conflict and the agent cannot resolve them without changing the intended meaning or violating an explicit requirement, escalate to the owner.

## Completion Criteria

A writing task is complete when:

- The chosen profile matches the purpose and audience.
- All applicable deterministic checks have run successfully.
- Actual violations are resolved, and remaining candidate matches have justified exceptions.
- The agent has reviewed accuracy, clarity, structure, and register.
- Style-only revisions preserve facts, claims, qualifiers, identifiers, and required syntax.
- The artifact follows its applicable specialized skill's structural requirements.
- Unresolved violations or incomplete verification are reported rather than presented as a pass.

## Expected Outcome

A reusable writing skill that can be invoked independently or by specialized skills. Its scripts perform repeatable mechanical checks, its references define the writing standards, and its workflow reserves editorial judgment for the agent and policy decisions for the owner.
