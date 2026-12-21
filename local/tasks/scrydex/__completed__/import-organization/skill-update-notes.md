# Skill Update: Import Convention

Read this before editing the existing skill (`SKILL.md`). The job is to add the import convention below to the skill, **keeping it project agnostic**, and to move every deterministic step into a script under the skill's `scripts/` folder.

`check_imports.py` comes with this brief. It's already written and tested, so use it as the skill's checker rather than writing a new one.

---

## 1. Keep it project agnostic

The skill must work for any codebase that follows these rules, not only scrydex.py.

* No project names, package names or domain names in the rules. Use placeholders:
  * `<root>`: the top-level package (e.g. `scrydex`)
  * `<shared>`: the package holding code shared between isolated packages (e.g. `lib`)
  * `<isolated>`: sub-packages that must never import each other (e.g. `pokemon`, `lorcana`, `mtg`)
* A concrete example is fine, but label it as one ("Example, from a TCG SDK: …") and keep it out of the rules themselves.
* The skill must say **how to find the values**: check the project's `CLAUDE.md`, `pyproject.toml` or docs first. If they aren't written down anywhere, infer `<root>` from the package layout and **ask the user** for `<isolated>` and `<shared>`. Never guess which packages are isolated.

---

## 2. The rules to add (generic form)

The rule of thumb: **relative imports may only look sideways or down, never up.** As soon as an import has to climb out of the current package, it uses the full `<root>.` path.

| Where is the thing? | How to import it |
|---|---|
| Sibling module | `from .module import X` |
| Sub-package below | `from .subpkg import X` (one level only) |
| Above the current package | `from <root>.module import X` |
| Shared code | `from <root>.<shared> import X` |

| Never | Code | Why |
|---|---|---|
| `from ..anything import X` | IMP001 | Relative imports never go up. |
| `from .subpkg.module import X` | IMP002 | Go through the sub-package's `__init__.py`. |
| `from <root>.pkg.module import X` | IMP003 | Same one-level rule for absolute imports. |
| `from <root> import X` (internally) | IMP004 | The top-level `__init__.py` is for end users, and going through it causes cycles. Only `<root>/__init__.py` itself is exempt. |
| An `<isolated>` package importing from another | IMP005 | Isolated packages share code only through `<shared>`. |
| `from <root>.<own pkg>.x import X` | IMP006 | Inside your own package, use a relative import. |

Rules apply inside `if TYPE_CHECKING:` blocks too. Standard library and third-party imports aren't covered.

---

## 3. What becomes a script, and what stays in SKILL.md

**Deterministic, so it goes in scripts:**

| Step | Script |
|---|---|
| Finding every violation (IMP001–IMP006) | `scripts/check_imports.py` (provided) |
| Working out the corrected import for IMP001, 002, 003 and 006 | Same script, printed as `suggest:` |
| Machine-readable output for agents | `check_imports.py --json` |
| `..` ban and import sorting | ruff (`TID252`, `I`), config below |

**Needs judgment, so it stays as instructions in SKILL.md:**

* Adding re-exports to a sub-package's `__init__.py` when an IMP002/IMP003 fix needs them, and updating `__all__`. Only re-export names that are actually imported from elsewhere.
* IMP004: deciding which package or module the name should come from. The script can't know where a top-level re-export originally comes from.
* IMP005: **report only, never fix.** Moving code into `<shared>` is a design decision for the user.
* Circular imports caused by a fix: **stop and report.** Don't work around them with function-level imports, and don't revert to a two-level import.

---

## 4. The workflow the skill should describe

1. Work out `<root>`, `<isolated>` and `<shared>` (section 1).
2. Run:
   ```bash
   python scripts/check_imports.py <dir containing root> --root <root> --isolated <pkg> <pkg> ... --json
   ```
3. Apply every fix that has a `suggest`, and add the re-exports those fixes need.
4. Fix IMP004 by hand. List IMP005 for the user.
5. Verify:
   ```bash
   python scripts/check_imports.py ... # must exit 0, apart from reported IMP005s
   ruff check <root> --select TID252,I --fix
   python -c "import <root>"           # catches circular imports
   python -m pytest                    # if the project has tests
   ```
6. Report: the files changed, the re-exports added, the IMP005 violations, the cycles found and the results of every verification command.

Optional ruff config for projects that want the `..` ban in their own lint:

```toml
[tool.ruff.lint]
extend-select = ["TID252", "I"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"
```

---

## 5. Editing rules for the skill itself

* Add the import convention as its own section (or file under `references/`) rather than scattering it through the existing content.
* Keep what the skill already covers unless it conflicts with these rules. If it does, flag the conflict to the user instead of silently overwriting it.
* Put `check_imports.py` in the skill's `scripts/` folder unchanged. If you have to change it, rerun it against a test package that has at least one example of each IMP code, plus clean files (sub-package `__init__` re-exports and the root `__init__.py`) that must not be flagged.
* The SKILL.md description (frontmatter) should say when to use the skill: writing, reviewing or sweeping imports in a Python package that follows this convention.