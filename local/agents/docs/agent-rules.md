# Rules

## Concept

Rules define the standards, constraints and invariants that agents must
follow when working within the codebase.

- Rules define WHAT must be true.
- Skills define HOW something is done.
- Scripts perform deterministic operations and enforce standards.
- Hooks define WHEN operations are triggered.
- Memory retains what agents have learned.

Rules should be comprehensive enough to establish consistent standards,
but should not unnecessarily consume the agent's context.

## Principles

- Codebase standards should live in rules rather than skills.
- Skills should reference applicable rules, not duplicate them.
- Each standard should have a single source of truth.
- Prefer deterministic enforcement over probabilistic compliance.
- If a standard can be enforced through a linter, test or script, do so.
- Rules should be concise, explicit and actionable.
- Scope rules to relevant files and directories where possible.
- Support progressive loading of rules at the section level.
- Avoid loading irrelevant rules into the agent's context.
- Selective loading must not make mandatory standards optional.

## Progressive Rule Loading

Rules may become large, comprehensive documents containing hundreds
or thousands of lines of standards, explanations and examples.

An agent should not need to read an entire document when only a
specific section is relevant to its current task.

Rules should support three levels of loading:

- Always loaded - Universal and critical constraints.
- Path-scoped   - Rules applicable to specific files or directories.
- On-demand     - Detailed standards retrieved by topic or section.

Detailed standards should remain outside automatically loaded rule
files to avoid unnecessary context consumption.

### Section-Based Retrieval

Markdown headers should act as addressable sections within a document.

For example:

```text
docstrings.md
├── General Requirements
├── Functions
│   ├── Parameters
│   ├── Return Values
│   └── Exceptions
├── Classes
└── Pydantic Models
    ├── Field Descriptions
    └── Schema Generation
```

An agent modifying Pydantic field descriptions should only need to
retrieve the relevant section and its mandatory dependencies, rather
than loading the entire docstring standard.

A deterministic script should handle section discovery and retrieval.

### Rule Retrieval Script

Create a reusable script that allows agents to:

- List available rule documents.
- List headers without loading section contents.
- Retrieve a section by heading, heading path or stable identifier.
- Retrieve multiple sections in a single operation.
- Include mandatory parent requirements and dependencies.
- Discover applicable rules based on file paths or topics.
- Detect invalid, ambiguous or missing section references.

Example proposed interface:

```bash
# List available standards
python read_rule.py --list

# List sections within a standard
python read_rule.py docstrings --list

# Retrieve a specific section
python read_rule.py docstrings \
    --section "Pydantic Models/Field Descriptions"

# Retrieve multiple sections
python read_rule.py docstrings \
    --section "Functions/Parameters" \
    --section "Functions/Return Values"
```

The script should return only the requested content and its required
dependencies.

### Rule Indexing

Consider generating a lightweight index of available rules and sections.

The index could contain:

- Rule identifier.
- Document path.
- Section heading and hierarchy.
- Applicable file paths.
- Applicable topics.
- Required dependencies.

The index should be generated deterministically from the source
documents wherever possible, rather than maintained manually.

Start with simple heading-based retrieval before introducing complex
indexing, dependency graphs or semantic search.

## Proposed Structure

```text
.claude/
├── rules/
│   ├── agent/
│   │   ├── behaviour.md
│   │   ├── skill-development.md
│   │   ├── script-development.md
│   │   └── memory-management.md
│   ├── codebase/
│   │   └── ...
│   └── rule-retrieval.md
│
├── standards/
│   ├── architecture.md
│   ├── naming.md
│   ├── testing.md
│   ├── security.md
│   ├── error-handling.md
│   ├── docstrings.md
│   └── ...
│
└── scripts/
    └── read_rule.py
```

- rules/     - Automatically loaded and path-scoped requirements.
- standards/ - Detailed, on-demand rule documents.
- scripts/   - Deterministic retrieval and enforcement mechanisms.

Both rules/ and standards/ contain rules conceptually. The physical
separation exists to control how they are loaded into agent context.

## Integration with Skills

Skills should declare or identify the rules required to perform
their workflow.

A skill should not duplicate the contents of a rule. Instead, it
should reference the relevant document or section.

For example, a docstring refactoring skill may require:

- docstrings/General Requirements
- docstrings/Functions/Parameters
- docstrings/Functions/Return Values

The retrieval script should resolve these references and return the
required content before the agent performs the relevant workflow steps.

This allows standards to evolve independently of the skills that
consume them.

## Deterministic Enforcement

Rules communicate standards but do not guarantee compliance.

Where possible, standards should be enforced through:

- Linters and formatters.
- Type checkers.
- Automated tests.
- Reusable validation scripts.
- Hooks and CI checks.

Existing tooling and configuration should remain the authoritative
source for machine-enforceable standards.

Rules should reference these mechanisms rather than duplicate their
configuration or implementation.

## Implementation Ideas

- Audit existing skills for embedded codebase standards.
- Extract standards from skills into dedicated rules.
- Identify duplicated or contradictory standards.
- Identify implicit standards by examining existing codebase patterns.
- Separate agent behaviour rules from codebase rules.
- Identify which standards can be enforced deterministically.
- Create reusable validation scripts where existing tooling is insufficient.
- Classify rules as always loaded, path-scoped or on-demand.
- Create a deterministic Markdown section retrieval script.
- Support hierarchical headings and stable section references.
- Generate a lightweight index of available standards.
- Identify mandatory dependencies between rule sections.
- Ensure skills reference the relevant rules and sections.
- Validate references between skills and rules.
- Use hooks and CI to automatically enforce machine-verifiable standards.
- Measure context consumption before and after progressive rule loading.

## Continuous Improvement

The retrospective skill should identify:

- Missing, ambiguous or outdated rules.
- Rules that agents repeatedly misunderstand or violate.
- Rules that could be replaced by deterministic enforcement.
- Standards unnecessarily duplicated across skills.
- Rules that consume context without providing meaningful value.
- Documents that would benefit from section-based retrieval.
- Rules that are loaded but rarely used.
- Rules that should be promoted from on-demand to mandatory loading.
- Missing dependencies between rule sections.
- Failures caused by agents not retrieving applicable standards.
- Opportunities to improve rule discovery and retrieval.

Proposed changes should be recorded in .claude/memory/improvements/
for Owner review.

## Open Questions

- How should mandatory rule retrieval be enforced?
- Should rule sections have stable identifiers independent of headings?
- How should dependencies between rule sections be represented?
- Can applicable rules be determined from file paths automatically?
- Should skills explicitly declare all required rule sections?
- Can hooks detect whether required standards have been retrieved?
- How should conflicting rules be resolved?
- Should the rule index be generated at runtime or committed?
- How can rule usage and context consumption be measured?
- When should a large rule document be split into smaller documents?

## Goal

Create a codebase where standards are explicitly defined, selectively
loaded and automatically enforced wherever possible.

Maintain comprehensive standards without requiring agents to load
comprehensive documents into their context.

Use Code to discover, retrieve and enforce standards.
Use Agent reasoning to interpret and apply them.
Use Owner judgment to establish and approve them.

Agents should spend their reasoning on problems that require intelligence,
not discovering, remembering and manually verifying established standards.