from __future__ import annotations

from errors import iCollectException


__all__ = (
    "DatabaseError",
    "DatabaseConnectionError",
    "InvalidDatabaseURL",
    "MissingDatabaseDriver",
    "SchemaDriftError",
    "DatabaseEncodeError",
    "DatabaseDecodeError",
    "RepositoryError",
    "DeleteRestrictedError",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class DatabaseError(iCollectException):
    """
    Base class for all database-layer errors.
    """


# ── Connection ────────────────────────────────────────────────────────────────
 
class DatabaseConnectionError(DatabaseError):
    """
    Raised when the database is unreachable or rejects connection,
    despite a well-formed configuration.
    """


class InvalidDatabaseURL(DatabaseError):
    """
    Raised when the database URL is malformed or unparseable.

    Attributes
    ----------
    url : `str`
        The invalid URL that was provided.
    """
    def __init__(self, url: str, reason: str) -> None:
        self.url = url
        super().__init__(f"Invalid database URL {url!r}: {reason}")


class MissingDatabaseDriver(DatabaseError):
    """
    Raised when the database URL specifies a driver that isn't installed.

    Attributes
    ----------
    driver : `str`
        The name of the missing driver module.
    """
    def __init__(self, driver: str) -> None:
        self.driver = driver
        super().__init__(
            f"Database driver {driver!r} is not installed — "
            f"check your dependencies."
        )

 
class SchemaDriftError(DatabaseError):
    """
    Raised when the live database schema does not match what the models
    declare — a missing table, a missing column, or a foreign key whose
    `ON DELETE` action never reached the database.

    Drift happens because `Database.create_all()` only ever *creates*
    tables: a table that already exists is left exactly as it was, so
    anything added to a model after the database was first built never
    reaches it. A missing column surfaces as an opaque `no such column`
    deep inside whichever read happens to run first; a missing delete
    action does not surface at all, it just quietly does the wrong thing.

    Attributes
    ----------
    missing_tables : `tuple[str, ...]`
        Tables declared by the models with no counterpart in the database.
    missing_columns : `tuple[tuple[str, str], ...]`
        `(table, column)` pairs declared by the models but absent from
        an existing table.
    wrong_delete_actions : `tuple[tuple[str, str, str, str | None], ...]`
        `(table, column, declared, live)` for each foreign key whose
        `ON DELETE` action differs from the model's.
    """
    def __init__(
        self,
        missing_tables:       tuple[str, ...],
        missing_columns:      tuple[tuple[str, str], ...],
        wrong_delete_actions: tuple[tuple[str, str, str, str | None], ...] = (),
    ) -> None:
        self.missing_tables       = missing_tables
        self.missing_columns      = missing_columns
        self.wrong_delete_actions = wrong_delete_actions

        parts: list[str] = []
        if missing_tables:
            parts.append("missing tables: " + ", ".join(missing_tables))
        if missing_columns:
            parts.append(
                "missing columns: "
                + ", ".join(f"{table}.{column}" for table, column in missing_columns)
            )
        if wrong_delete_actions:
            parts.append(
                "wrong delete actions: "
                + ", ".join(
                    f"{table}.{column} is "
                    f"{live or 'NO ACTION'}, expected {declared}"
                    for table, column, declared, live in wrong_delete_actions
                )
            )

        super().__init__(
            "Database schema is out of date with the models — "
            + "; ".join(parts)
            + ". Write an Alembic revision for the change and run "
              "`alembic upgrade head`."
        )


# ── Models ────────────────────────────────────────────────────────────────

class DatabaseEncodeError(TypeError):
    """
    Raised when a Python value cannot be encoded for database storage.
    """

    def __init__(
        self,
        expected:  type | str | list[type | str],
        got_type:  str,
        got_value: object,
    ) -> None:
        if isinstance(expected, list):
            names = [
                e.__name__ if isinstance(e, type) 
                else e for e in expected
            ]
            
            if len(names) == 1:
                expected_str = names[0]
            else:
                expected_str = ", ".join(names[:-1]) + f", or {names[-1]}"
        else:
            expected_str = expected.__name__ if isinstance(expected, type) else expected

        super().__init__(
            f"Expected {expected_str}, got {got_type}: {got_value!r}"
        )


class DatabaseDecodeError(ValueError):
    """
    Raised when a database value cannot be decoded into its expected Python type.
    """

    def __init__(
        self,
        type_name: type | str,
        value:     object,
    ) -> None:
        name = type_name.__name__ if isinstance(type_name, type) else type_name
        super().__init__(
            f"Unknown {name} value in database: {value!r} — "
            f"this may indicate a missing migration or corrupted data."
        )


# ── Repositories ──────────────────────────────────────────────────────────────
 
class RepositoryError(DatabaseError):
    """
    Base class for errors raised by the repository layer when a
    database-level constraint prevents an operation from completing
    as requested.
    """
    
    
class DeleteRestrictedError(RepositoryError):
    """
    Raised when attempting to hard-delete an entity that's still
    referenced by another entity via a RESTRICT foreign key.

    Attributes
    ----------
    entity : str
        A human-readable label for the entity being deleted (e.g.
        "card", "print").
    entity_id : str
        The ID of the entity that couldn't be deleted.
    referenced_by : str
        A human-readable label for what's referencing it (e.g.
        "prints", "copies").
    """
    def __init__(self, entity: str, entity_id: str, referenced_by: str) -> None:
        self.entity = entity
        self.entity_id = entity_id
        self.referenced_by = referenced_by
        super().__init__(
            f"Cannot delete {entity} {entity_id!r} — {referenced_by} "
            f"still reference it."
        )