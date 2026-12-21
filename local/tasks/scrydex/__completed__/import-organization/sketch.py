"""Import convention sketch for scrydex.py.

Rule of thumb: relative imports may only look SIDEWAYS or DOWN, never UP.
As soon as an import has to climb out of the current package, write the
full ``scrydex.`` path instead. Domains never import from each other;
anything they share lives in ``scrydex.lib``.

Mock layout (this file pretends to be ``scrydex/pokemon/client.py``)::

    scrydex/
    ├── __init__.py              public surface (__all__), for end users only
    ├── errors.py                UP       -> absolute
    ├── lib/                     SHARED   -> absolute (scrydex.lib)
    │   ├── __init__.py          re-exports ScrydexModel
    │   └── models.py
    ├── lorcana/                 ✗ ANOTHER DOMAIN, never imported from here
    │   └── ...
    └── pokemon/
        ├── __init__.py
        ├── client.py            ★ YOU ARE HERE
        ├── domain.py            SIDEWAYS -> relative (.)
        └── models/
            ├── __init__.py      DOWN     -> relative (.models), re-exports PokemonCardModel
            └── card.py          (never reached into directly from outside models/)
"""

# ---------------------------------------------------------------------------
# SIDEWAYS: a sibling module in my own package.
# A single dot means "my package", so this is allowed.
# ---------------------------------------------------------------------------
from .domain import PokemonDomain

# ---------------------------------------------------------------------------
# DOWN: a sub-package below me.
# Still starts with a single dot, so still allowed. Go ONE level down only:
# import from the sub-package itself, whose __init__.py re-exports its
# public names. Don't reach past it into the module that defines the name.
#
#   from .models.card import PokemonCardModel   # ✗ two levels down
# ---------------------------------------------------------------------------
from .models import PokemonCardModel  # ✓ models/__init__.py re-exports it

# ---------------------------------------------------------------------------
# UP: something that lives above my package.
# Climbing out with `..` is NOT allowed, so use the full path.
#
#   from ..errors import NotFoundError        # ✗ banned (ruff TID252)
# ---------------------------------------------------------------------------
from scrydex.errors import NotFoundError  # ✓

# ---------------------------------------------------------------------------
# SHARED: code every domain needs lives in scrydex.lib.
# Getting there means going up first, so use the full path. Same one-level
# rule as DOWN: import from the package, not the module inside it.
#
#   from ..lib import ScrydexModel                  # ✗ banned (relative up)
#   from scrydex.lib.models import ScrydexModel     # ✗ reaches past lib/__init__.py
# ---------------------------------------------------------------------------
from scrydex.lib import ScrydexModel  # ✓

# ---------------------------------------------------------------------------
# DOMAIN ISOLATION: domains are isolated from one another and NEVER import
# from each other, absolute or relative. If Pokémon and Lorcana both need
# something, it moves into scrydex.lib and both import it from there.
#
#   from ..lorcana import LorcanaCardModel          # ✗ banned (relative up)
#   from scrydex.lorcana import LorcanaCardModel    # ✗ banned (cross-domain)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# NEVER THE TOP-LEVEL PACKAGE: sub-package __init__.py files are fine to
# import from (see DOWN and SHARED), but the top-level `scrydex` package is
# off-limits inside the SDK. scrydex/__init__.py imports from almost
# everything to build __all__, so going through it causes circular imports.
#
#   from scrydex import NotFoundError         # ✗ end-user style, not internal
#   from scrydex.errors import NotFoundError  # ✓ straight to where it lives
# ---------------------------------------------------------------------------


# Quick reference:
#
#   Where is the thing?          How to import it
#   ---------------------------  ----------------------------------------
#   next to me (sibling)         from .module import X
#   below me (sub-package)       from .subpkg import X
#   above me                     from scrydex.module import X
#   shared across domains        from scrydex.lib import X
#   never                        from .subpkg.module import X
#   never                        from ..anything import X
#   never (another domain)       from scrydex.<other_domain> import X
#   never (internally)           from scrydex import X