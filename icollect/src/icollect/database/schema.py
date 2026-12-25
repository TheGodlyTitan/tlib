from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import inspect

from .errors import SchemaDriftError

if TYPE_CHECKING:
    from sqlalchemy import Table
    from sqlalchemy.engine import Connection


__all__ = (
    "SchemaDrift",
    "compare_schema",
)


# `NO ACTION` is what a foreign key with no explicit clause means, so the
# two are the same thing said differently and neither is worth reporting
# as a difference from "nothing declared".
_NO_ACTION = frozenset({None, "", "NO ACTION"})


class SchemaDrift:
    """
    What the models declare and the live database does not match.

    Only one direction is reported. A table, column, or delete action
    present in the database but absent from the models is left alone —
    nothing queries it — whereas the reverse breaks reads of that model
    or silently changes what a delete does, so it is the only half worth
    failing on.

    Attributes
    ----------
    missing_tables : `tuple[str, ...]`
        Tables declared by the models with no counterpart in the
        database, sorted by name.
    missing_columns : `tuple[tuple[str, str], ...]`
        `(table, column)` pairs declared by the models but absent from
        an existing table, sorted. Tables that are missing entirely are
        not also listed here — their columns would be noise.
    wrong_delete_actions : `tuple[tuple[str, str, str, str | None], ...]`
        `(table, column, declared, live)` for every foreign key whose
        model declares an `ON DELETE` action the database does not have,
        sorted. `live` is None when the database has no action at all.
    """

    __slots__ = (
        "missing_tables",
        "missing_columns",
        "wrong_delete_actions",
    )

    def __init__(
        self,
        missing_tables:       tuple[str, ...]                         = (),
        missing_columns:      tuple[tuple[str, str], ...]             = (),
        wrong_delete_actions: tuple[tuple[str, str, str, str | None], ...] = (),
    ) -> None:
        self.missing_tables       = missing_tables
        self.missing_columns      = missing_columns
        self.wrong_delete_actions = wrong_delete_actions

    def __bool__(self) -> bool:
        """Return True if anything disagrees."""
        return bool(
            self.missing_tables
            or self.missing_columns
            or self.wrong_delete_actions
        )

    def __repr__(self) -> str:
        return (
            f"SchemaDrift(missing_tables={self.missing_tables!r}, "
            f"missing_columns={self.missing_columns!r}, "
            f"wrong_delete_actions={self.wrong_delete_actions!r})"
        )

    def raise_if_drifted(self) -> None:
        """
        Raise `SchemaDriftError` describing the drift, if there is any.

        Raises
        ------
        `SchemaDriftError`
            If the database disagrees with the models about any declared
            table, column, or delete action.
        """
        if self:
            raise SchemaDriftError(
                self.missing_tables,
                self.missing_columns,
                self.wrong_delete_actions,
            )


def _declared_actions(table: Table) -> dict[tuple[str, ...], str]:
    """
    The `ON DELETE` action each of a model's foreign keys declares,
    keyed by its constrained columns. Keys with no action are omitted.
    """
    declared: dict[tuple[str, ...], str] = {}

    for constraint in table.foreign_key_constraints:
        action = (constraint.ondelete or "").upper()
        if action and action not in _NO_ACTION:
            columns = tuple(column.name for column in constraint.columns)
            declared[columns] = action

    return declared


def _live_actions(inspector, table: str) -> dict[tuple[str, ...], str | None]:
    """
    The `ON DELETE` action the database has per foreign key, keyed by its
    constrained columns. `None` where there is none.
    """
    live: dict[tuple[str, ...], str | None] = {}

    for key in inspector.get_foreign_keys(table):
        action = ((key.get("options") or {}).get("ondelete") or "").upper()
        columns = tuple(key["constrained_columns"])
        live[columns] = None if action in _NO_ACTION else action

    return live


def compare_schema(connection: Connection) -> SchemaDrift:
    """
    Compare `Base.metadata` against the schema the connection sees.

    Synchronous by design — it reflects the database, so callers on the
    async engine reach it through `connection.run_sync`.

    Parameters
    ----------
    connection : `Connection`
        A synchronous connection to the database to inspect.

    Returns
    -------
    `SchemaDrift`
        Where the models and the database disagree. Falsy when they
        agree.
    """
    from database.models import Base

    inspector = inspect(connection)
    present   = set(inspector.get_table_names())

    missing_tables:  list[str]             = []
    missing_columns: list[tuple[str, str]] = []
    wrong_actions:   list[tuple[str, str, str, str | None]] = []

    for name, table in sorted(Base.metadata.tables.items()):
        if name not in present:
            missing_tables.append(name)
            continue

        live = {column["name"] for column in inspector.get_columns(name)}
        missing_columns.extend(
            (name, column.name)
            for column in table.columns
            if column.name not in live
        )

        # A foreign key with no action still blocks a parent delete — SQL
        # falls back to NO ACTION — so this rarely breaks a read the way a
        # missing column does. It silently changes what a delete means,
        # though: a CASCADE that never reached the database turns a
        # cleanup into a constraint failure.
        actions = _live_actions(inspector, name)
        for columns, declared in _declared_actions(table).items():
            if columns not in actions:
                # The foreign key itself is absent. That is a structural
                # difference this check does not model; reporting it as a
                # wrong action would be misleading.
                continue
            if actions[columns] != declared:
                wrong_actions.append(
                    (name, ", ".join(columns), declared, actions[columns])
                )

    return SchemaDrift(
        tuple(missing_tables),
        tuple(sorted(missing_columns)),
        tuple(sorted(wrong_actions)),
    )
