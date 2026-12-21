CREATE TABLE IF NOT EXISTS scrydex_responses (
    request_key TEXT PRIMARY KEY,   -- canonical request URL
    path        TEXT NOT NULL,      -- e.g. /pokemon/v1/cards
    params      TEXT NOT NULL,      -- canonical query params as JSON
    api_version TEXT NOT NULL,
    body        TEXT NOT NULL CHECK (json_valid(body)),
    fetched_at  TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS scrydex_responses_path_idx
    ON scrydex_responses (path);

CREATE INDEX IF NOT EXISTS scrydex_responses_fetched_at_idx
    ON scrydex_responses (fetched_at);