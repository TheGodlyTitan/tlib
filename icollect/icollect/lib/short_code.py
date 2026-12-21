from __future__ import annotations

import random
import string


__all__ = (
    "ShortCode",
    "CodeSpaceExhausted",
)


class CodeSpaceExhausted(Exception):
    """
    Raised when every possible code in a ShortCode subclass's
    character space is already taken.

    Attributes
    ----------
    code_type : `type[ShortCode]`
        The ShortCode subclass whose space was exhausted.
    space_size : `int`
        The total number of possible codes for that subclass.
    """

    def __init__(self, code_type: type, space_size: int) -> None:
        self.code_type = code_type
        self.space_size = space_size
        super().__init__(
            f"{code_type.__name__} space exhausted — "
            f"{space_size} codes are taken"
        )


class ShortCode(str):
    """
    A short, random, alphanumeric identifier — generated fresh and
    checked for uniqueness within some caller-supplied scope (e.g.
    per player, per marketplace listing pool).

    Subclass and override LENGTH/CHARSET to customize the shape of
    a specific kind of code (e.g. CopyTag, ListingTag).
    """

    LENGTH  = 5
    CHARSET = string.ascii_uppercase + string.digits

    @classmethod
    def generate(cls) -> ShortCode:
        """
        Generate a new random code.

        Returns
        -------
        ShortCode
            A newly generated code, not checked against any existing
            set — see `generate_unique` for collision avoidance.
        """
        return cls("".join(random.choices(cls.CHARSET, k=cls.LENGTH)))

    @classmethod
    def generate_unique(cls, existing: set[str]) -> ShortCode:
        """
        Generate a code guaranteed not to be in the existing set.

        Parameters
        ----------
        existing : set[str]
            Codes already in use, to avoid colliding with.

        Returns
        -------
        ShortCode
            A newly generated, unique code.

        Raises
        ------
        CodeSpaceExhausted
            If the entire code space is exhausted.
        """
        space_size = len(cls.CHARSET) ** cls.LENGTH
        for _ in range(space_size):
            candidate = cls.generate()
            if candidate not in existing:
                return candidate

        raise CodeSpaceExhausted(cls, space_size)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({str(self)!r})"