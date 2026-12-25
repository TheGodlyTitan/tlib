/*
The tables every game has. `{prefix}` is replaced for each game.

One row holds one entity, with its payload as JSON, so a field the SDK does
not know is still kept. Other columns exist only where a query needs one.
There are no foreign keys: a card carries its whole expansion, so rows can be
written in any order.
*/

CREATE TABLE IF NOT EXISTS {prefix}_expansions (
    id         TEXT PRIMARY KEY,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL
) STRICT;


-- A `has_` column is 1 if the payload carried the data, and is set back to 0
-- when an event says that data changed.
CREATE TABLE IF NOT EXISTS {prefix}_cards (
    id                   TEXT    PRIMARY KEY,
    expansion_id         TEXT    NOT NULL,
    expansion_sort_order INTEGER NOT NULL,
    data                 TEXT    NOT NULL CHECK (json_valid(data)),
    has_raw_prices       INTEGER NOT NULL,
    has_graded_prices    INTEGER NOT NULL,
    has_pop_reports      INTEGER NOT NULL,
    fetched_at           TEXT    NOT NULL
) STRICT;

CREATE INDEX IF NOT EXISTS {prefix}_cards_expansion_idx
    ON {prefix}_cards (expansion_id, expansion_sort_order);


-- Reports and prices are taken out of the card's `data`, so one can be read
-- without the other.
CREATE TABLE IF NOT EXISTS {prefix}_pop_reports (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant)
) STRICT, WITHOUT ROWID;


-- `kind` has no CHECK, so a kind the API adds later is stored and does not
-- reject the card.
CREATE TABLE IF NOT EXISTS {prefix}_prices (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant, kind)
) STRICT, WITHOUT ROWID;
