-- Runs as the dataset owner role with search_path = the dataset schema: no schema prefix needed here.
-- Additive only. Once registered, this file never changes: the next change is 0002_<what>.sql.
CREATE TABLE IF NOT EXISTS records (
    id            text        PRIMARY KEY,
    data          jsonb       NOT NULL,
    row_hash      text        NOT NULL,
    source_id     text        NOT NULL,
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    note          text
);

-- One row per insert or change of a record: the changefeed Tool pages over pos.
-- pos is safe as a feed position only with one writer: fetch has "concurrencyLimit": 1 (serving-tools.md, Changefeed).
CREATE TABLE IF NOT EXISTS record_changes (
    pos        bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    record_id  text        NOT NULL,
    op         text        NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS record_changes_record_id ON record_changes (record_id);
