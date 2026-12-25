from __future__ import annotations

from pydantic import (
    field_validator,
    BaseModel,
    Field,
)
from utils.pydantic import (
    validate_dotted_path,
    validate_unique, 
)


class ExtensionLoaderConfig(BaseModel):
    """
    Extension discovery and loading behavior.

    Extensions are discovered dynamically — every immediate
    subpackage of each listed package that exposes an
    `async def setup(bot)` is loaded automatically. This config
    controls where to look, what to skip, and what must load first.

    Attributes
    ----------
    packages : `list[str]`
        Dotted package paths to scan for extensions (e.g.
        "extensions"). Each immediate subpackage with a valid
        setup(bot) is loaded.
    excluded : `set[str]`
        Extension names to skip during discovery, even if found.
        A null/empty YAML value is treated the same as an empty
        set — nothing excluded.
    load_first : `list[str]`
        Extension names that must be loaded before the rest, in the
        given order. Every other discovered extension loads after,
        in discovery order.
    """

    # ── Attributes ────────────────────────────────────────────────────────────
    
    packages:   list[str]
    excluded:   set[str]  = Field(default_factory=set)
    load_first: list[str] = Field(default_factory=list)

    # ── Validation ────────────────────────────────────────────────────────────
    
    @field_validator("packages")
    @classmethod
    def validate_packages(cls, value: list[str]) -> list[str]:
        """
        Ensure each package path is a valid dotted module path, and
        that there are no duplicate entries. Doesn't check that the
        package actually exists or is importable — that's verified
        at discovery time instead, where a failure is directly
        actionable.

        Parameters
        ----------
        value : list[str]
            The raw list of package paths.

        Returns
        -------
        list[str]
            The value, unchanged, once validated.

        Raises
        ------
        ValueError
            If any entry is malformed, or a duplicate is found.
        """
        for package in value:
            validate_dotted_path(package)
        validate_unique(value)
        return value

    @field_validator("excluded", mode="before")
    @classmethod
    def validate_excluded(cls, value: list[str] | None) -> set[str]:
        """
        Treat a YAML null for this field as empty, then ensure no
        duplicate entries and convert to a set.

        Parameters
        ----------
        value : list[str] | None
            The raw value provided for this field.

        Returns
        -------
        set[str]
            The validated, deduplicated set.

        Raises
        ------
        ValueError
            If a duplicate is found.
        """
        value = value or []
        validate_unique(value)
        return set(value)

    @field_validator("load_first", mode="before")
    @classmethod
    def validate_load_first(cls, value: list[str] | None) -> list[str]:
        """
        Ensure each entry is a valid dotted module path, and that
        there are no duplicate entries. A null YAML value is treated
        as an empty list.

        Parameters
        ----------
        value : list[str] | None
            The raw list of extension names to load first, or None.

        Returns
        -------
        list[str]
            The value, unchanged, once validated.

        Raises
        ------
        ValueError
            If any entry is malformed, or a duplicate is found.
        """
        value = value or []
        for name in value:
            validate_dotted_path(name)
        validate_unique(value)
        return value