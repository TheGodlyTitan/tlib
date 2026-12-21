# v5 - Import Organization

Read this whole file before you change anything. Your job is to bring every import inside the `scrydex` package in line with the convention below. **The sweep only changes imports.** Don't rename, move or refactor anything else unless a step here tells you to.

---

## The convention

The rule of thumb: **relative imports may only look sideways or down, never up.** As soon as an import has to climb out of the current package, it uses the full `scrydex.` path.

| Where is the thing? | How to import it |
|---|---|
| Next to me (sibling module) | `from .module import X` |
| Below me (sub-package) | `from .subpkg import X` |
| Above me | `from scrydex.module import X` |
| Shared across domains | `from scrydex.lib import X` |

**Never:**

| Pattern | Why |
|---|---|
| `from ..anything import X` | Relative imports never go up. |
| `from .subpkg.module import X` | Only go one level down: import from the sub-package's `__init__.py`. |
| `from scrydex.lib.module import X` | Same one-level rule: import from `scrydex.lib`. |
| `from scrydex.<other_domain> import X` | Domains are isolated and never import from each other. |
| `from scrydex import X` (inside the SDK) | The top-level `__init__.py` imports from almost everything, so going through it causes circular imports. It's for end users only. |

### Worked example

From `scrydex/pokemon/client.py`:

```
scrydex/
├── __init__.py              public surface (__all__), for end users only
├── errors.py                UP       -> from scrydex.errors import NotFoundError
├── lib/                     SHARED   -> from scrydex.lib import ScrydexModel
├── lorcana/                 ✗ another domain, never imported from pokemon/
└── pokemon/
    ├── client.py            ★ you are here
    ├── domain.py            SIDEWAYS -> from .domain import PokemonDomain
    └── models/
        ├── __init__.py      DOWN     -> from .models import PokemonCardModel
        └── card.py          ✗ never `from .models.card import ...`
```

---

## Procedure

1. **Map the package first.** List every package (directories with an `__init__.py`) and note which are domains (`pokemon`, `lorcana`, `mtg` and so on) and which are shared (`lib`, `errors.py` and other top-level modules). Don't change anything during this step.

2. **Go through the files one at a time.** For each `import` / `from ... import` statement inside `scrydex/`, sort it into one of the cases below and fix it.

   | Found | Fix |
   |---|---|
   | `from ..x import Y` (any number of dots ≥ 2) | Rewrite as an absolute import: `from scrydex.<resolved path> import Y`. Then apply the one-level rule. |
   | `from .sub.module import Y` | Change it to `from .sub import Y`. If `sub/__init__.py` doesn't re-export `Y`, add it there (see step 3). |
   | `from scrydex.pkg.module import Y`, where `pkg` is a package | Change it to `from scrydex.pkg import Y` and make sure the re-export exists. |
   | `from scrydex import Y` inside the SDK | Point it at the package or module where `Y` actually lives. |
   | Domain A importing from domain B | **Don't fix this yourself.** Record it in the report (see below). |
   | Already compliant | Leave it alone. |

3. **Adding re-exports.** When a sub-package's `__init__.py` needs to expose a name:
   * Add `from .module import Name` to that `__init__.py`. That's a DOWN import, so it's allowed.
   * If that `__init__.py` has an `__all__`, add the name to it.
   * Only re-export names that other packages actually import. Don't re-export a module's whole contents just in case.

4. **Keep everything else as it is.** Leave alone:
   * Imports inside `if TYPE_CHECKING:` blocks. Apply the same rules to them, but keep them inside the block.
   * The top-level `scrydex/__init__.py`. Its job is building the public surface, so it may import from anywhere inside the package. Just make sure it uses relative DOWN imports (`from .pokemon import ...`).
   * The order of imports, apart from what ruff's isort rule (`I`) fixes.
   * Standard library and third-party imports. This convention covers only imports from inside `scrydex`.

5. **Circular imports.** If a fix causes a circular import (usually because a sub-package's `__init__.py` now imports something that imports back into it), **stop and report it**. Don't break the cycle with a local or function-level import, and don't revert to the two-level form. A cycle means a design decision has to be made first.

---

## Cross-domain violations

Domains must never import from each other. If you find one, **don't move code into `scrydex.lib` yourself.** Deciding what counts as shared is a design call. Instead, list each violation in your report:

```
scrydex/pokemon/foo.py:12  from scrydex.lorcana import Supertype
  -> suggest: move <name> to scrydex.lib? / duplicate per domain?
```

---

## Verification

Run these after the sweep. All of them must pass before you report that you're done.

```bash
ruff check scrydex --select TID252,I --fix   # no `..` imports, sorted
ruff check scrydex                           # full lint, no new errors
python -c "import scrydex"                   # top-level import works (catches cycles)
python -m pytest                             # tests still pass
lint-imports                                 # import-linter, if configured
```

Use this ruff configuration in `pyproject.toml`. Add it if it's missing:

```toml
[tool.ruff.lint]
extend-select = ["TID252", "I"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"  # allow `.x`, forbid `..x`
```

Ruff can't catch domain isolation, the one-level rule or `from scrydex import X` inside the SDK. Check those three by hand, for example with:

```bash
grep -rnE "from \.\w+\.\w+ import" scrydex          # two-level relative
grep -rnE "^\s*from scrydex import" scrydex --include=*.py | grep -v "^scrydex/__init__.py"
```

---

## Report back with

1. The number of files changed and imports rewritten.
2. Any re-exports you added, and which `__init__.py` each went into.
3. Cross-domain violations (not fixed, only listed).
4. Circular imports you ran into (not fixed, only listed).
5. The result of every verification command.