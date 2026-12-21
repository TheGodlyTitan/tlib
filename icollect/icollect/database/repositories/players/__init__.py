"""
Player Repositories
~~~~~~~~~~~~~~~~~~~
Read and write everything a player owns.

`PlayerRepository` and `GradingRepository` are the two built on the
shared `CrudRepository` / `SoftDeleteRepository` tiers, because their
rows are the only ones here keyed on an `id` of their own — a player
has one account and any number of grading submissions, and a
resolution addresses one of them. The rest hang off `player_id` and
share `PlayerStateRepository` instead — one tier for per-player state,
where every write is an upsert and a missing row means the zero value.
"""
from .repository   import PlayerStateRepository
from .players      import PlayerRepository
from .balances     import BalanceRepository
from .wishlist     import WishlistRepository
from .grading      import GradingRepository
from .levels       import LevelRepository
from .unlocks      import UnlockRepository
from .achievements import AchievementRepository
from .stats        import StatRepository
from .settings     import SettingRepository
from .visits       import VisitRepository
from .dailies      import DailyRepository
from .pity         import PityRepository
from .bans         import BanRepository


__all__ = (
    "AchievementRepository",
    "PlayerStateRepository",
    "WishlistRepository",
    "BalanceRepository",
    "GradingRepository",
    "SettingRepository",
    "PlayerRepository",
    "UnlockRepository",
    "DailyRepository",
    "LevelRepository",
    "VisitRepository",
    "PityRepository",
    "StatRepository",
    "BanRepository",
)
