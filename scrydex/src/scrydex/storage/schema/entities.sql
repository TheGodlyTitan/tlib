/*
The entity tables every game has, rendered once per `TCG`.

`{prefix}` is replaced with `scrydex_<package>` -- see
`ScrydexStorage._init_schema`, which is also the only place the
substitution happens. This file was six near-identical ones until
docs/proposals/v4/complete/001-collapse-per-domain-copies.md; a
column added to the card shape is one edit here rather than six.

One row per entity: a retrieval key, the whole payload as JSON, and when
it was fetched. A field the SDK has not learned yet is stored anyway, an
insert has no children to order, and a read is the payload the API sent
rather than something reassembled from a dozen tables.

Scalar columns exist only where a query already needs one. The two
`expansion_id` columns answer the collection reads; promoting anything
else waits for a caller that filters on it.

No foreign keys. A card carries its whole expansion, so the expansion row
is a convenience rather than a dependency, and nothing has to be written
in a particular order.

A game with a table no other game has keeps a file of its own, named
`<package>.sql` and loaded after this one -- pokemon.sql and
one_piece.sql are the two.
*/

CREATE TABLE IF NOT EXISTS {prefix}_expansions (
    id         TEXT PRIMARY KEY,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL
) STRICT;


-- The three `includes_` columns record what `data` holds, not what was
-- asked for: every card request asks for every `include`, so a 0 is the
-- API declining to serve the field. A row written before the SDK asked
-- carries 0 too, and reads as absent until a `get` wanting it pays once
-- to fill it in.
CREATE TABLE IF NOT EXISTS {prefix}_cards (
    id                     TEXT    PRIMARY KEY,
    expansion_id           TEXT    NOT NULL,
    expansion_sort_order   INTEGER NOT NULL,
    data                   TEXT    NOT NULL CHECK (json_valid(data)),
    includes_pop_report    INTEGER NOT NULL,
    includes_raw_prices    INTEGER NOT NULL,
    includes_graded_prices INTEGER NOT NULL,
    fetched_at             TEXT    NOT NULL
) STRICT;

-- Both collection reads order by set position within an expansion.
CREATE INDEX IF NOT EXISTS {prefix}_cards_expansion_idx
    ON {prefix}_cards (expansion_id, expansion_sort_order);


-- Pop reports and prices are the half of a card that moves. They arrive
-- inside the card payload, per variant, and they are what a caller
-- refreshes on its own cadence -- so they are rows of their own rather
-- than fields of `{prefix}_cards.data`, which holds the card as the API
-- served it with these two emptied out. `CardRepository`'s `_split` takes
-- them out on the way in and `_inline` puts them back on the way out,
-- so there is still one model and one validation path.
--
-- Keyed by the variant, because both arrive per variant and a card has
-- several. No foreign key to the cards table: these rows are written in
-- the same statement run as the card row, and `card_id` is a column of
-- the card payload either way.
--
-- `data` and not `pop_report`/`prices`, so `StorageManager` counts and
-- clears these tables with every other -- it finds an entity table by
-- looking for that column.
CREATE TABLE IF NOT EXISTS {prefix}_pop_reports (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant)
) STRICT, WITHOUT ROWID;


-- Raw and graded arrive under the one `include` and are split apart
-- here, because a card may carry one and not the other on any plan --
-- which is also why `{prefix}_cards` records the two separately.
--
-- No CHECK on `kind`: it is whatever the payload's `type` says, and a
-- third kind the API grows has to be stored rather than reject the card
-- that carried it. That is the same bargain the JSON `data` column
-- makes with a field the SDK has never heard of.
CREATE TABLE IF NOT EXISTS {prefix}_prices (
    card_id    TEXT NOT NULL,
    variant    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    data       TEXT NOT NULL CHECK (json_valid(data)),
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (card_id, variant, kind)
) STRICT, WITHOUT ROWID;
