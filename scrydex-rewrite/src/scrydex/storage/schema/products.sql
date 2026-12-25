/* Sealed products, for the games that have them. */

CREATE TABLE IF NOT EXISTS {prefix}_products (
    id           TEXT PRIMARY KEY,
    expansion_id TEXT NOT NULL,
    data         TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at   TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS {prefix}_products_expansion_idx
    ON {prefix}_products (expansion_id);
