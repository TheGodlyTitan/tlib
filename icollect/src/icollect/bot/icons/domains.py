from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import (
    AchievementDifficulty,
    AchievementGroup,
    CardRarity,
    CardSupertype,
    CardEnergy,
    CopyGrade,
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    Currency,
    PokeBall,
)

if TYPE_CHECKING:
    from pathlib import Path
    from .registry import IconRegistry


__all__ = (
    "register_core_domains",
)



def register_core_domains(icons: IconRegistry, icons_path: Path) -> None:
    """
    Register the eleven enum domains every build serves.

    Called once from `BotClient.__init__`, right after `IconRegistry` is
    constructed — the same way an extension registers its own domain
    from `setup(bot)`, just for the enums the core game owns rather than
    one extension. Keeping this a plain function instead of baking it
    into `IconRegistry.__init__` means a bare `IconRegistry` starts with
    no registrations at all, which is what makes it possible to test the
    class against a small enum of its own.

    Parameters
    ----------
    icons : `IconRegistry`
        The registry to register against.
    icons_path : `Path`
        `IconsConfig.path` — the directory `enums.yml` lives in.
    """
    enums_path = icons_path / "enums.yml"
    for enum_cls, section in (
        (AchievementDifficulty, "achievement_difficulty"),
        (AchievementGroup,      "achievement_group"),
        (SeriesCategory,        "category"),
        (Currency,              "currency"),
        (CardEnergy,            "energy"),
        (CopyGrade,             "copy_grade"),
        (ExpansionType,         "expansion_type"),
        (PokeBall,              "pokeball"),
        (CardRarity,            "rarity"),
        (SeriesEra,             "series_era"),
        (CardSupertype,         "supertype"),
    ):
        icons.register(enum_cls, path=enums_path, section=section)
