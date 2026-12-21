# v5 - Documentation Redux

## Overview

Existing docstrings are not up-to par for release and require a 
review, and update.

## Current State

The current state has many flaws with its docstrings,


## Rulings
| Applies to | Concern | Rule |
|---|---|---|
| Docstring | Purpose | Describe the contract: inputs, outputs, errors and side effects. Put the reasons for a choice in a comment beside the code or in the commit message. |
| Docstring | Audience | Write for callers. Don't describe a symbol by how tests or reviewers use it. |
| Docstring | Summary line | Always a complete sentence saying what the code does or returns. Put links in `Notes` or `See Also`. |
| Docstring | Required sections | Fill in `Parameters`, `Returns` and `Raises` before writing anything else. Leave the extra prose out before you leave a section out. |
| Docstring | Missing docstrings | Every public class, function, method, property and constant has a docstring, even a one-line one. |
| Docstring | One symbol per docstring | A docstring covers only the symbol it's attached to. Give each constant its own. |
| Docstring | Parameter types | The type in `Parameters` matches the annotation, including any type alias. |
| Docstring | Units | Give units for every numeric parameter, return value and constant (seconds, bytes, items). |
| Docstring | Errors | Put failure conditions in `Raises` as facts, without blaming or lecturing the caller. |
| Docstring | Guarantees | State a guarantee as a plain promise ("Never raises.") without saying how bad breaking it would be. |
| Docstring | Scope | Describe only the thing being documented. Don't describe other modules or name the code that uses it. |
| Docstring | Behavior it doesn't have | Say what the code does. Add a "doesn't" only when a caller would reasonably expect the opposite. |
| Docstring | Rejected alternatives | Don't list them. |
| Docstring | Limitations | List known limitations in a `Notes` section, one plain line each, without advice. |
| Both | Future work | Leave plans and "if this ever…" advice out of docstrings. Use a standard `TODO:` comment or an issue. |
| Both | Markers | Use only standard markers (`TODO`, `FIXME`, `NOTE`). No project-specific tags. |
| Both | Plain language | Use plain sentences that make sense on the first read. No metaphors or clever phrasing. |
| Both | Emphasis | State the constraint itself. Don't tell the reader it matters ("the point", "load-bearing", "deliberately", "on purpose"). |
| Both | Facts another symbol controls | Name the symbol instead of repeating its current value. |
| Both | Facts about external systems | State a third party's behavior once, in one place, with a link to the reference. Point to it from everywhere else. |
| Both | Repeating an explanation | Explain a behavior once, where it lives, and point to it from everywhere else. |
| Both | Invariants | Document a constraint at the code that has to keep it. Elsewhere, point to it in one line. |
| Both | Change history | Don't refer to earlier versions ("now", "no longer", "this removes"). Describe how it works today. |
| Both | How a fact was verified | State the fact without saying how it was confirmed, chosen or observed. |
| Both | Formatting | Use one layout for every docstring and one dash style throughout. |
| Comment | Purpose | Explain only what the code can't show: a non-obvious reason, a hidden constraint, or a fact from outside the code. |
| Comment | Defending choices | Don't argue for layout, style, log levels or similar choices. Leave the argument out. |
| Comment | Restating the code | Leave it out. |
| Comment | Nothing to say | Don't write a comment that says there's nothing to add. Delete it. |
| Comment | Length | Keep it as short as it can be while staying correct. One line is usually enough. |