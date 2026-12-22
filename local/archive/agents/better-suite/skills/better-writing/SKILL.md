---
name: better-writing
description: >
  Drafts and edits prose for a specific reader without changing what it
  promises. Use when asked to write, rewrite, shorten, tighten, polish or
  reword text such as documentation, release notes, announcements, proposals,
  emails or messages, or to improve tone and clarity. Not for docstring rules,
  commit messages, routine status replies, or deciding the facts the text
  should state.
metadata:
  version: "1.0.0"
---

# Better Writing

Give the reader what they need first, and change nothing the facts do not
support. "Supported on Python 3.11 and 3.12 only" never becomes "supports Python
3.11 and later".

## Workflow

1. Identify the reader, the requested output, and the facts that must survive:
   versions, numbers, thresholds, conditions, exclusions, uncertainty, names,
   commands and quotations. Ask only when an ambiguity would change the meaning.
2. Write it under the standards below. A project style guide or an owner
   preference wins over them wherever it preserves meaning.
3. Check it.
   - **Edit:** compare with the source, line by line. For a longer piece, search
     or diff for every number, version and command.
   - **New draft:** trace each factual claim to supplied material or a source you
     opened. Remove or flag the rest.

A short edit is one read, one rewrite and one comparison. Return the text without
a report about it.

Load at most one reference, and none for a short edit:

- `references/technical.md` for operational docs, release notes and engineering
  explanations.
- `references/conversational.md` for messages where tone or the relationship
  matters.

## Standards

- Open with the action, result or claim the reader needs.
- Use plain words, concrete verbs and the project's existing names. Use one name
  for one thing.
- Say who does what, and under which conditions.
- Keep qualifiers that carry meaning, such as "only", "may" and "at least".
  Remove those that carry none.
- Cut filler, throat-clearing, repeated conclusions and praise of the subject.
- Prefer a direct statement to "not just X, but Y" and similar constructions.
- Do not use em dashes, except where syntax or an exact quotation requires one.
- Use a list for parallel items and prose for reasoning.
- In a targeted edit, leave everything else exactly as supplied.

## Boundaries

- Domain owners decide technical content and required structure. If clear wording
  depends on an unsettled claim, flag it. Do not settle it yourself.
- When editing instructions for people or agents, keep every requirement,
  condition and literal. Flag any wording change that could weaken one.
