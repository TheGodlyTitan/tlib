from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    BigInteger, 
    ForeignKey, 
    String, 
)
from sqlalchemy.orm import (
    Mapped, 
    mapped_column
)

from .declarative import Base
from .mixins import TimestampMixin


class PrintSequence(
    Base,
    TimestampMixin
):
    """
    Monotonically incrementing sequence counter per card print.

    One row per print. Incremented atomically each time a new copy is created.
    Never decremented — sequence numbers are permanent even if the copy is
    deleted, guaranteeing no two copies of the same print ever share a number.

    Attributes
    ----------
    print_id : `PrintID`
        The print this sequence counter belongs to. Primary key.
    next_sequence : `int`
        The last sequence number assigned. Starts at 0.
    """

    __tablename__ = "print_sequence"

    print_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("prints.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    
    last_sequence: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
    )
    
    # ── Constraints ───────────────────────────────────────────────────────────
    
    __table_args__ = (
        CheckConstraint(
            "last_sequence >= 0", 
            name="ck_print_sequence_non_negative"
        ),
    )