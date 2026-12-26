CREATE TABLE IF NOT EXISTS scrydex_metadata (
    id          INTEGER PRIMARY KEY CHECK (id = 1),  -- single row
    sdk_version TEXT    NOT NULL,  -- version that last wrote the database
    api_version TEXT    NOT NULL
) STRICT;


CREATE TABLE IF NOT EXISTS scrydex_responses (
    request_key TEXT PRIMARY KEY,   -- path and encoded query
    path        TEXT NOT NULL,      -- e.g. /pokemon/v1/cards
    params      TEXT NOT NULL,      -- encoded query
    api_version TEXT NOT NULL,
    body        TEXT NOT NULL CHECK (json_valid(body)),
    fetched_at  TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS scrydex_responses_path_idx
    ON scrydex_responses (path);

CREATE INDEX IF NOT EXISTS scrydex_responses_fetched_at_idx
    ON scrydex_responses (fetched_at);


-- Which collections were read whole, and what the plan served with them.
-- The flags are recorded because rows cannot show them: a card nobody has
-- graded has no graded prices on any plan.
CREATE TABLE IF NOT EXISTS scrydex_coverage (
    tcg               TEXT    NOT NULL,  -- the game's path segment
    resource          TEXT    NOT NULL,  -- cards | expansions | sealed
    language          TEXT    NOT NULL,  -- '' for every language
    expansion_id      TEXT    NOT NULL,  -- '' for a game-wide collection
    record_count      INTEGER NOT NULL,  -- records the API says it holds
    synced_at         TEXT    NOT NULL,
    has_raw_prices    INTEGER NOT NULL,
    has_graded_prices INTEGER NOT NULL,
    has_pop_reports   INTEGER NOT NULL,
    PRIMARY KEY (tcg, resource, language, expansion_id)
) STRICT;


-- When an event last said that data had changed. A request sent before then
-- may be answered with the old data after it.
CREATE TABLE IF NOT EXISTS scrydex_marks (
    mark         INTEGER PRIMARY KEY AUTOINCREMENT,  -- never used again
    prefix       TEXT    NOT NULL,  -- of the game's tables
    expansion_id TEXT    NOT NULL,
    feature      TEXT    NOT NULL,
    UNIQUE (prefix, expansion_id, feature)
) STRICT;


-- When every page of a collection was last read. A collection with a record
-- that cannot be a row is read, and never held whole.
CREATE TABLE IF NOT EXISTS scrydex_reads (
    tcg          TEXT NOT NULL,
    resource     TEXT NOT NULL,
    language     TEXT NOT NULL,
    expansion_id TEXT NOT NULL,
    read_at      TEXT NOT NULL,
    PRIMARY KEY (tcg, resource, language, expansion_id)
) STRICT, WITHOUT ROWID;
