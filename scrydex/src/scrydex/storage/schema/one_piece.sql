/*
The table One Piece has and the shared schema does not.

Its cards and expansions are entities.sql's, loaded first; what is left
here is the sealed products the API serves for this game and Pokemon.

The same shape as pokemon.sql's: one row per entity, the payload as
JSON, and `expansion_id` promoted because `get_expansion_products`
filters on it.
*/

CREATE TABLE IF NOT EXISTS scrydex_one_piece_products (
    id           TEXT PRIMARY KEY,
    expansion_id TEXT NOT NULL,
    data         TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at   TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS scrydex_one_piece_products_expansion_idx
    ON scrydex_one_piece_products (expansion_id);
