CREATE TABLE IF NOT EXISTS scrydex_coverage (
    tcg               TEXT    NOT NULL,  -- the game's path segment
    resource          TEXT    NOT NULL,  -- cards | expansions | sealed
    expansion_id      TEXT    NOT NULL,  -- '' for a game-wide collection
    record_count      INTEGER NOT NULL,  -- records the API says it holds
    synced_at         TEXT    NOT NULL,  -- when that count was read
    has_raw_prices    INTEGER NOT NULL DEFAULT 0,
    has_graded_prices INTEGER NOT NULL DEFAULT 0,
    has_pop_reports   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tcg, resource, expansion_id)
) STRICT;
