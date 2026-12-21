/*
The tables Pokemon has and the shared schema does not.

Its cards and expansions are entities.sql's, loaded first; what is left
here is the two entities the API serves for this game alone.

The price-history tables were here too, declared and indexed for code
nobody has written -- no repository read them, no resource exists, and
the endpoint needs the Growth plan. They were dropped in
docs/proposals/v4/complete/003-bound-the-database-and-give-it-an-api.md
and are three lines to put back when that resource lands. An existing
database keeps its own: `CREATE TABLE IF NOT EXISTS` removed leaves the
table alone, orphaned and empty.

The same shape as the shared tables: one row per entity, the payload as
JSON, and `expansion_id` promoted on products because
`get_expansion_products` filters on it.
*/

CREATE TABLE IF NOT EXISTS scrydex_pokemon_products (
    id           TEXT PRIMARY KEY,
    expansion_id TEXT NOT NULL,
    data         TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at   TEXT NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS scrydex_pokemon_products_expansion_idx
    ON scrydex_pokemon_products (expansion_id);


/*
Listings for a card, stored as snapshots.

Each row is one snapshot: the top-N listings for a card under one sort
order (e.g. the 100 newest). The whole row is replaced on every refresh,
so the listings within it were always fetched together and never mix old
and new data. A snapshot still ages as a unit; `updated_at` says how
current it is. Price trends live in the price history table, not here.

Pokemon is the only known endpoint with listings; other games follow
the same shape.

`updated_at` is written explicitly on every upsert, from the response's
own timestamp. The default is only a backstop, and spells the same
offset `ScrydexResponse.stamp` writes rather than `Z`, because every
freshness read in the SDK compares these strings lexicographically.
*/

CREATE TABLE IF NOT EXISTS scrydex_pokemon_listings (
    card_id    TEXT NOT NULL,
    sort       TEXT NOT NULL CHECK (
                   sort IN ('newest', 'oldest', 'cheapest', 'priciest')
               ),
    params     TEXT NOT NULL CHECK (json_valid(params)),
    data       TEXT NOT NULL CHECK (json_valid(data)),
    updated_at TEXT NOT NULL DEFAULT (
                   strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')
               ),
    PRIMARY KEY (card_id, sort)
) STRICT, WITHOUT ROWID;
