"""
Icons
~~~~~
The emoji registry every embed and control draws through, loaded once
at startup from `config/icons/` and reloadable from the admin panel.

Three modules because there are three things: what a load pass found
(`coverage`), the registry that performs it (`registry`), and the
domains this client registers (`domains`). Every importer wants
`IconRegistry`, so the split costs no call site anything.
"""
from .coverage import IconCoverage
from .registry import IconRegistry
from .domains  import register_core_domains


__all__ = (
    "IconCoverage",
    "IconRegistry",
    "register_core_domains",
)
