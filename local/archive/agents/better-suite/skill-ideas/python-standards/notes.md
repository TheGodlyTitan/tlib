# New Skill

ideas for skills for the models that work on my projects, using
conventions and standards that work well for the codebases of my creations.

## Python Standards (`python-standards`)

Establishes Python coding standards, formatting conventions, naming conventions, documentation practices, and code organization. Use when writing, modifying, reviewing, or refactoring Python code.

### References

Each reference defines the standards governing a particular area of python development.
A small specification that defines
- Scope: What area does this standard govern
- Rules: What must or should be done
- Conventions: What patterns should be followed
- Examples: What does correct implemenations look like
- Anti-patterns: What should agents/developers avoid

| Reference                   | What it standardizes                   | Primary question
|-----------------------------|----------------------------------------|-----------------
| `naming-conventions.md`     | Identifier names and capitalization    | What should things be called?
| `formatting-conventions.md` | Visual code presentation               | How should code look?
| `import-organization.md`    | Import declarations and ordering       | How should dependencies be imported?
| `module-organization.md`    | Files, packages, and module boundaries | Where should code live?
| `class-organization.md`     | Internal class structure               | How should classes be structured?
| `function-organization.md`  | Function and method design             | How should operations be structured?
| `comment-standards.md`      | Inline and block comments              | How should implementation details be explained?
| `docstring-standards.md`    | Structured code documentation          | How should code interfaces be documented?
| `type-hinting.md`           | Static type annotations                | How should types be expressed?
| `error-handling.md`         | Exceptions and failure management      | How should failures be handled?
| `logging-standards.md`      | Application logging                    | How should execution and failures be recorded?
| `testing-standards.md`      | Automated testing practices            | How should correctness be verified?

| Naming Conventions | Defines how identifies are named throughout python code.
| Formatting Conventions | Defines visual presentation and formatting of python code.
| Import Organization | Defines how imports are structured and maintained.
| Class Organization | Defines how classes are structued internally.
| Comment Standards | Defines how explanatory comments should be written and maintained
| Docstring Standards | Defines documentation requirements for python code.
| Type Hinting | Defines how static typing is used throughout python code.
| Error Handling | Defines how exceptions and failure conditions are managed
| Module Organization | Defines how code is devided into modules, packages, and files.
| Testing Standards | Defines how to write, organize, and execute and mantain automated tests.
| Function Organization | Defines how functions and methods are designed and structured.
| Logging Standards | Defines logging is implemented and used throughout python code.


### Library Specific Conventions

Defines standards and preferred practices for third-party Python libraries, including dependency usage, configuration, integration, and implementation patterns. Use when working with supported external libraries.

Each represents one specific library and defines the standards for implementing it.


#### Pydantic
> This is just a list of potental canidates for my specificications
> Things should only be added to the skill if its not the norm
> Or has a particialr convention that is not the general default.
> 
- Model definitions and organization
- Field declarations and defaults
- Model configuration
- Validators and seralizers
- Custom types and annotations
- Nested models and composition
- Model inherantance
- Validation and error handling
- TypeAdapter usage
- Strict vs lax validation
- Performance considerations
- Anti-patterns and preferred alternatives

> Maybe combine with `python-standards` into a single domain
> where non-std lib get there own reference sub-dir

