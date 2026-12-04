# Database and migrations

Read this when you write or change `schema/migrations/*.sql` or `tests/sql/*.sql` of a data package, or when a registration fails in `StaticChecks`, `Migrations`, `PackageTests` or an upgrade plan with a migration code.

## What the package gets

| Thing | Name | Rule |
|---|---|---|
| Schema | `ds_` + package name with `-` turned into `_` | Package `example` (repo `dp-example`) gets `ds_example`; `my-data` gets `ds_my_data`. `dataset.schema` in `dataplatform.json` must be exactly this, else `DatasetSchemaMismatch`. |
| Write role | `<schema>_rw` | Owns the schema. Runs your migrations, `tests/sql`, operator Tools and every step with `db: dataset` (`${dataset.connString}`). |
| Read role | `<schema>_ro` | Can `SELECT` every table of the schema. Runs public Tools (read-only transaction), tool tests and the data contract test. |
| Extensions | `vector`, `unaccent` | The Host installs them (normally in `public`, which is on your search path). Use them unqualified. You cannot create extensions. |

- The Host creates the schema, both roles and their grants. Never do it yourself.
- There is no version suffix in the schema name. One package name = one schema for its whole life.
- The schema name is at most 60 characters, so keep the package name short.

## How migrations run

- Folder: the `dataset.migrations` path of the manifest (usually `schema/migrations`). It must hold at least one `.sql` file (`MigrationsDirMissing`).
- File name: `NNNN_name.sql`, regex `^\d{4}_[a-z0-9_]+\.sql$`. Numbers strictly increase; gaps are fine. Else `MigrationOrder`.
- Files run in name order, as `<schema>_rw`, with `search_path = <schema>, public`.
- One transaction per file. Statements are split on `;` outside quotes, comments and `$$` bodies.
- Each applied file is journalled with its SHA-256. On an upgrade only files not yet journalled run.

## Rule 1: do not schema-qualify names

Write `CREATE TABLE items`, not `CREATE TABLE ds_example.items`.
Reason: any `x.y` whose `x` is not your schema is refused, and on an upgrade the package tests run your migrations again in a scratch schema `<schema>_pt`; a hard-coded schema name points at the live schema there and fails or tests the wrong schema. Real packages never qualify.

## Rule 2: only these statements are allowed

The checker is default-deny. A statement must match one row below.

| Allowed shape | Note |
|---|---|
| `CREATE TABLE` | Not `CREATE UNLOGGED`/`TEMP TABLE` (the shape must start `CREATE TABLE`). |
| `CREATE [UNIQUE] INDEX` | Not `CONCURRENTLY`: it cannot run inside the file's transaction. |
| `ALTER TABLE ... ADD ...` | Columns and constraints. |
| `ALTER TABLE ... ALTER [COLUMN] c SET STORAGE ...` / `SET EXPRESSION AS (...)` | |
| `CREATE TEXT SEARCH CONFIGURATION` | |
| `ALTER TEXT SEARCH CONFIGURATION ... ADD MAPPING` / `ALTER MAPPING` | |
| `CREATE [OR REPLACE] FUNCTION` | |
| `CREATE [OR REPLACE] TRIGGER` | Not `CREATE CONSTRAINT TRIGGER`. |
| `INSERT INTO` | Seed rows; `ON CONFLICT DO NOTHING`/`DO UPDATE` is fine. |

Everything else fails with `MigrationForbidden: <file>:<line>: <first two words> is not a permitted migration statement`. That includes `CREATE VIEW`, `CREATE MATERIALIZED VIEW`, `CREATE SEQUENCE`, `CREATE TYPE`, `CREATE SCHEMA`, `CREATE EXTENSION`, `CREATE ROLE`, `GRANT`, `REVOKE`, `COMMENT ON`, `DO $$ ... $$`, `COPY`, `ALTER FUNCTION`, `ALTER TABLE ... ENABLE ...`.
Instead of a view, write a `SQL` function (`RETURNS TABLE (...)`) and call it from the Tool.

## Rule 3: these are refused even inside an allowed shape

Checked first, on every statement. Keywords in comments, string literals and `$$` bodies are ignored.

| Refused | Code | Reason |
|---|---|---|
| Any statement that starts with `DROP` | `MigrationNotAdditive` | Migrations are additive only. |
| `ALTER ...` containing the word `DROP` | `MigrationNotAdditive` | Same. |
| `ALTER ...` containing the word `RENAME` | `MigrationNotAdditive` | Renames break readers. |
| `ALTER ... ALTER COLUMN ... TYPE` (also `SET DATA TYPE`) | `MigrationNotAdditive` | Type changes break readers. |
| Statements starting `TRUNCATE`, `DELETE`, `UPDATE` | `MigrationNotAdditive` | No data rewrites in migrations. |
| `SECURITY DEFINER` | `MigrationForbidden` | No privilege escalation. |
| `SET ROLE`, `SET SESSION AUTHORIZATION`, `SET session_authorization` in a `CREATE FUNCTION` | `MigrationForbidden` | Same. |
| `OWNER TO` | `MigrationForbidden` | Ownership stays with the Host. |
| `set_config` outside a `$$` body | `MigrationForbidden` | No session tampering. |
| `ALTER TABLE ...` with any `SET` not followed by `STORAGE` or `EXPRESSION` | `MigrationForbidden` | Blocks `SET SCHEMA`, `SET LOGGED`, options. |
| A qualified name `x.y` where `x` is not your schema, a table alias, `NEW`, `OLD` or `EXCLUDED` | `MigrationForbidden` | Stay inside your schema (`public.`, `pg_catalog.`, `information_schema.` too). |

Message forms: `<file>:<line>: <rule> is not allowed in a migration` and `<file>:<line>: reference to schema '<x>' outside <schema>`.

Trap: `ALTER TABLE t ADD CONSTRAINT fk ... ON DELETE SET NULL` is refused by the `ALTER TABLE ... SET` row. Put such a foreign key in the `CREATE TABLE`, or use `ON DELETE CASCADE`/`RESTRICT`.

## Tiny examples

Good:

```sql
-- 0001_init.sql
CREATE TABLE IF NOT EXISTS items (
    id uuid PRIMARY KEY,
    title text NOT NULL,
    embedding vector(768)
);
CREATE INDEX IF NOT EXISTS items_title_idx ON items (title);
```

Bad, with the reason:

```sql
CREATE TABLE ds_example.items (id int);   -- schema-qualified: fails in the upgrade scratch schema
ALTER TABLE items DROP COLUMN title;          -- MigrationNotAdditive
ALTER TABLE items RENAME COLUMN a TO b;       -- MigrationNotAdditive
ALTER TABLE items ALTER COLUMN id TYPE bigint; -- MigrationNotAdditive
UPDATE items SET title = '';                  -- MigrationNotAdditive
CREATE VIEW items_v AS SELECT * FROM items;   -- MigrationForbidden (not an allowed shape)
GRANT SELECT ON items TO someone;             -- MigrationForbidden
CREATE TABLE public.t (id int);               -- MigrationForbidden (foreign schema)
```

## Functions

- Write `CREATE OR REPLACE FUNCTION`. Required on upgrade, harmless on first install.
- A function body (`$$ ... $$`) is not scanned, so it may `UPDATE` or `DELETE`. It still runs with the caller's rights.
- Add `SET search_path FROM CURRENT` to a function that a step class or an operator Tool calls. Reason: their connections do not put your schema on the search path; this pins it to your schema.
- `OR REPLACE` cannot change a function's return type or argument list (Postgres refuses: `MigrationFailed`). Add a new function with a new name instead, for example `items_feed_v2`.

## Triggers

- Allowed: `CREATE TRIGGER` and `CREATE OR REPLACE TRIGGER`. Not `CREATE CONSTRAINT TRIGGER`.
- Only on your own tables; a trigger on another schema's table is refused.
- The trigger function must not be `SECURITY DEFINER`; it runs as the writing role.
- In a new file of an upgrade use `CREATE OR REPLACE TRIGGER`.

```sql
CREATE OR REPLACE FUNCTION items_touch() RETURNS trigger LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
BEGIN
  INSERT INTO item_changes (item_id) SELECT id FROM new_rows;
  RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER items_touch AFTER INSERT ON items
  REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION items_touch();
```

## Upgrades: extra rules

An upgrade (new version of a registered package) is planned first; the plan blocks on these:

| Rule | Code | Fix |
|---|---|---|
| A file already applied was edited | `MigrationHashChanged` | Revert it byte for byte. Put the change in a new file. |
| A file already applied was deleted | `MigrationRemoved` | Restore it. |
| A new file is numbered below the highest applied file | `MigrationOutOfOrder` | Renumber it above. |
| A new file breaks Rule 2 or 3 | `MigrationForbidden` / `MigrationNotAdditive` | Fix the statement. |
| A new file is not repeatable | `MigrationNotIdempotent` | See below. |
| A table of the data contract disappeared | `TableRemoved` | Keep it in the contract. |
| A column of the data contract disappeared | `ColumnRemoved` | Keep it. |
| A column's `physicalType` changed in the contract | `ColumnTypeChanged` | Keep the type. |

Repeatable means every statement of a NEW file can run twice (a crash between the data commit and the journal write is retried):

- `CREATE TABLE IF NOT EXISTS`, `CREATE [UNIQUE] INDEX IF NOT EXISTS`.
- `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`.
- `CREATE OR REPLACE FUNCTION`, `CREATE OR REPLACE TRIGGER`.
- `INSERT` with `ON CONFLICT DO NOTHING` (the check does not test this; do it anyway).

Write every file this way from the start; then upgrades never trip.

Never edit, rename or delete a released migration file. Never move a git tag: fix forward with a new file and a new version.

## A breaking data change

The data contract tables and columns can only grow. `releases.breakingChanges` does not unblock `TableRemoved`, `ColumnRemoved` or `ColumnTypeChanged` (it only unblocks breaking Tool changes).

Do it additively:

1. Add the new column or table (new name), or a new function `..._v2`.
2. Fill it from the step classes (or a function), not with `UPDATE` in a migration.
3. Switch the Tools to the new object; keep the old one in the contract, mark it deprecated in its description.

The only way to start the schema over is an admin action: unregister the package, drop its data, register it again as new. All data is lost and must be ingested again.

## tests/sql

A package must have at least one file under `tests/sql/*.sql` or `tests/tools/*.json` (`PackageTestsMissing`).

- Each SQL test runs as `<schema>_rw`, `search_path = <schema>, public`, in one transaction that is rolled back. You may insert fixtures first.
- The LAST statement that returns columns is the verdict: exactly one row whose first column is boolean `true`.
- Failure text: `Package test '<file>' failed: returned false` / `first column must be boolean (was <type>)` / `returned <n> rows, expected exactly 1` / the Postgres error.
- The dataset is empty except rows your migrations `INSERT`. On an upgrade the tests run in a fresh scratch schema `<schema>_pt` built from all migrations. Never assume live data.

```sql
-- tests/sql/001_items_table.sql
SELECT count(*) = 1 FROM information_schema.tables
 WHERE table_schema = current_schema() AND table_name = 'items';
```

Tool tests: `tests/tools/<name>.json` = `{ "tool": "<tool name>", "params": { ... }, "expect": { "minRows": 0, "maxRows": 50 } }`. They run as `<schema>_ro` in a read-only transaction, on the same empty dataset, so `minRows` above 0 needs seed rows.

## Check before you push

Run the checks locally against a throwaway Postgres 17 with `vector` and `unaccent` (image `pgvector/pgvector:pg17`):

1. Scan every migration against Rules 1-3 and the file-name rule.
2. Create a role `<schema>_rw` and the schema owned by it, then apply all migrations as that role with `search_path = <schema>, public`, one transaction per file.
3. Apply every file a second time into the same schema to prove it is repeatable.
4. Run each `tests/sql` file in a transaction as that role, roll back, and check the verdict row is `true`.
