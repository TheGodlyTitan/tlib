CREATE TABLE IF NOT EXISTS scrydex_metadata (
    id          INTEGER PRIMARY KEY CHECK (id = 1),  -- single row
    sdk_version TEXT    NOT NULL,  -- version that last wrote the database
    api_version TEXT    NOT NULL,
    -- A mirror of `PRAGMA user_version`, which is the real ledger:
    -- see storage/migrations/. Kept because an older release reads
    -- this column and nothing else to tell that a newer one wrote
    -- the file. Step v006 adds it to a table written without it.
    schema_version INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL
        DEFAULT (strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')),
    updated_at  TEXT    NOT NULL
        DEFAULT (strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'))
) STRICT;


CREATE TRIGGER IF NOT EXISTS scrydex_metadata_touch
AFTER UPDATE ON scrydex_metadata
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE scrydex_metadata
    SET updated_at = strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')
    WHERE id = NEW.id;
END;

