/*
Listing snapshots, which only Pokemon has.

One row is the first listings of one card in one order. It is replaced whole,
so its listings were always fetched together.
*/

CREATE TABLE IF NOT EXISTS scrydex_pokemon_listings (
    card_id    TEXT NOT NULL,
    sort       TEXT NOT NULL CHECK (
                   sort IN ('newest', 'oldest', 'cheapest', 'priciest')
               ),
    params     TEXT NOT NULL CHECK (json_valid(params)),
    data       TEXT NOT NULL CHECK (json_valid(data)),
    updated_at TEXT NOT NULL,
    tried_at   TEXT NOT NULL,  -- when it was last asked for again
    PRIMARY KEY (card_id, sort)
) STRICT, WITHOUT ROWID;
