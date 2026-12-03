# Serving tools

Read this when you write or change a file under `serving/tools/`, or when a registration fails in `StaticChecks` or `Tools`, or a Tool is missing from the Gateway.
Examples use package `example` (repo `dp-example`, schema `ds_example`) and the table `items (id uuid PK, title text, created_at timestamptz, updated_at timestamptz)`.

## What a Tool is

A Tool is two files with the same name: `<name>.json` (description, parameters, limits) and `<name>.sql` (one query).

| Folder | Audience |
|---|---|
| `serving/tools/public/` | Public: API clients and AI agents with a Grant. Read-only. |
| `serving/tools/operator/` | Operator: signed-in Operators (Console Screens). May write. |

`serving/` is the folder of `dataset.contract` in `dataplatform.json` (usually `serving/dataset.odcs.yaml`).

- Name: file name without extension, regex `^[a-z][a-z0-9_]*$`, at least 2 characters.
- A name is unique across both folders.
- A `.json` without `.sql`, or a `.sql` without `.json`, fails registration (`ToolInvalid`).
- The MCP name is `<package>_<tool>`. It must be at most 64 characters of `[A-Za-z0-9_-]`. Keep package + tool names short, and do not repeat the package name in the Tool name (package `airports`, Tool `page` → `airports_page`).

## The JSON file

Validated by the Tool JSON Schema (version 1). Unknown keys are refused.

| Key | Required | Type | Meaning |
|---|---|---|---|
| `description` | yes | string, not empty | Shown to REST, OpenAPI and MCP clients. See "Write the description". |
| `version` | yes | integer >= 1 | Tool version. Never lower than the registered one (`ToolVersionRegression`). Raise it when parameters, output or behaviour change. |
| `parameters` | yes | JSON Schema, `"type": "object"` | Caller arguments. Each property `p` is the SQL parameter `@p`. Use `{"type":"object","properties":{}}` for none. |
| `context` | no | object | Values the Gateway fills; the caller can never set them. Key: `^_?[a-z][a-z0-9_]*$` (start it with `_`). Value: `tenant.id`, `key.id`, `now` or `grant.<name>`. Example `{"_now": "now"}` gives `@_now`. |
| `fragments` | no | object | SQL text chosen by an enum parameter, inserted at `{{name}}`. See "Fragments". |
| `annotations` | no | object | `readOnlyHint`, `idempotentHint`, `destructiveHint`, `openWorldHint` (booleans only). |
| `maxRows` | no | integer >= 1 | Most rows per call. |
| `maxBytes` | no | integer >= 1 | Most JSON bytes of `data` per call. |
| `timeoutMs` | no | integer >= 1 | Statement timeout. |
| `pagination` | no | string | `none` (default), `offset`, `keyset:<column>`, `changefeed:<column>`. |
| `deprecated` | no | boolean | Mark before you remove the Tool. See "Breaking changes". |
| `output` | no | `{"columns": {"<col>": <JSON Schema>}}` | Overrides the output schema of some columns (for example the shape of a `jsonb` column). Other columns are inferred. |

Annotation rules (`ToolAnnotationConflict`):

- A public Tool must not set `destructiveHint: true`.
- An operator Tool must not set `readOnlyHint: true`.

## Parameter types

The Gateway validates arguments against `parameters` and applies each property's `default`. The SQL type of `@p` comes from its schema:

| JSON Schema | SQL type |
|---|---|
| `integer` | `bigint` |
| `number` | `numeric` |
| `boolean` | `boolean` |
| `string` + `format: uuid` | `uuid` |
| `string` + `format: date` | `date` |
| `string` + `format: date-time` | `timestamptz` |
| `array` of `integer` | `bigint[]` |
| `array` of `string` | `text[]` |
| anything else | `text` |
| context `now` | `timestamptz` |
| other context keys | `text` |

- `type` is one type, or one type plus `"null"` (`["integer","null"]`). Two real types fail (`ToolInvalid`).
- Every parameter is nullable. A missing optional argument without `default` is `NULL`.
- Write `WHERE (@chain IS NULL OR chain = @chain)` for optional filters. No cast is needed; a cast like `@q::text` is allowed.

## SQL rules

| Rule | Reason |
|---|---|
| Exactly one statement. No trailing `;`. | Public SQL is wrapped as a subquery `SELECT * FROM (<your sql>) AS t ...`; a `;` breaks the call although registration passes. |
| Do not end the file with a `--` comment (end with a newline or code). | Same wrapping: the comment would swallow the closing `)`. |
| Do not schema-qualify names: `FROM items`, not `FROM ds_example.items`. | `search_path` is `<schema>, public`. |
| Use `@name` for parameters. Every `@name` must be a `parameters` property, a `context` key or an `x-embed` `into` name. | `ToolParamMissingInSchema`. |
| Every property and context key must be used as `@name` (or be a fragment name). | `ToolParamUnusedInSql`. |
| A name cannot be both a property and a context key. | `ToolParamAmbiguous`. |
| `@name` and `{{name}}` inside comments, `'...'`, `E'...'`, `$$...$$` and `"..."` do not count. | The scanner skips comments, literals and quoted identifiers. |
| The SQL must `PREPARE` against the migrated dataset, once per fragment alternative. | `ToolPrepareFailed`: a missing table, column or type mismatch. |
| Public SQL must not modify data (no `INSERT`/`UPDATE`/`DELETE`, also not in a CTE). | It runs as `<schema>_ro` in a `READ ONLY` transaction; the plan is checked for writes. |
| Return named columns (`AS name`). Do not use `SELECT *` from joins with duplicate names. | Column names become the output schema and JSON keys. |
| Do not use the parameter names `cursor`, `limit` (changefeed only) or anything starting with `__`. | Reserved by the Gateway; the Tool is left out of the catalog. |

Helper code you need (views are not allowed in migrations): write a `CREATE OR REPLACE FUNCTION ... RETURNS TABLE (...)` in a migration and call it from the Tool: `SELECT * FROM items_feed_v1() ORDER BY pos`.

Package tool tests bind a missing argument as `NULL`; they do not apply `default`. Write `COALESCE(@take, 20)` when the SQL needs the default value.

## Fragments

Use a fragment only to switch fixed SQL text, for example the sort order. The text comes from the JSON, never from the caller.

```json
"parameters": { "type": "object", "properties": {
  "order": { "type": "string", "enum": ["newest", "title"], "default": "newest" } } },
"fragments": { "order": { "newest": "created_at DESC, id", "title": "title, id" } }
```

```sql
SELECT id, title, created_at FROM items ORDER BY {{order}}
```

- The fragment name equals an enum parameter. Its keys equal the enum values. Give the parameter a `default`.
- `{{name}}` without a `fragments` entry: `FragmentUndefined`. An entry never used: `FragmentUnused`.
- A keyset or changefeed Tool must keep its key column first in EVERY alternative.

## Public and operator Tools

| | Public | Operator |
|---|---|---|
| Who calls | API clients and AI agents of a Tenant with a Grant; also Console Screens | Signed-in Operators only (Console Screens, operator API) |
| Surface | REST `GET /v1/<package>/<tool>?p=v`, MCP tool `<package>_<tool>`, OpenAPI | `POST /internal/v1/<package>/<tool>` with a JSON body, on the Gateway internal listener, Operator JWT. Console Screens reach it through `context.tools.call`. |
| Visible on public surfaces | Only to callers whose Grant allows it | Never (answers like an unknown Tool) |
| Database role | `<schema>_ro`, `READ ONLY` transaction | `<schema>_rw`, one transaction |
| Writes | Never | Allowed; every changed row is audited and can be undone |
| Pagination | Applied by the Gateway | Not applied: page with your own `take`/`skip` parameters |
| Grants and licences | A `Public` Grant needs a licensed dataset (every `sources[]` in `dataplatform.json` has a licence) | Not grantable to Tenants |

Operator Tool rules:

- End with a `SELECT` that returns what changed, for example `affected_rows`. A caller needs it to know if anything happened.
- Make a repeated call safe: guard with `WHERE` on the current state.
- Give every table a primary key. Audit and undo identify rows by it.
- Data-modifying CTEs see the old snapshot in the same statement. Read changed values from `RETURNING`, not from the table.

## Pagination

Write the inner query without `LIMIT`/`OFFSET` (exception: operator Tools). The Gateway wraps it and reads `maxRows + 1` rows to know if more exist.

| `pagination` | What the Gateway does | Your SQL must |
|---|---|---|
| `none` | `LIMIT` only. `next` is always `null`. | Return a bounded result. |
| `offset` | `OFFSET <cursor> LIMIT ...`. | Have a deterministic `ORDER BY` (end it with a unique column). |
| `keyset:<col>` | `WHERE t.<col> > <cursor>` (`<` for `DESC`), re-sorted by `<col>`. | Put `<col>` FIRST in the top-level `ORDER BY`, as a bare column (a qualified `t.<col>` in a join counts as bare), optional `ASC`/`DESC`, no `NULLS ...`, no expression. Return `<col>`. Values unique and not null. |
| `changefeed:<col>` | Like keyset, ascending only. `next` = key of the last row, also on the last page; an empty page returns the sent cursor. Caller may send `limit` (page size). Rows are never shortened. | Same as keyset, ascending. A row = a record the consumer upserts (include an `op` column for deletes). Do not declare a `limit` parameter. |

- The caller sends `cursor` = the `next` of the previous answer. The Gateway adds `cursor` (and `limit` for changefeed) to the REST, MCP and OpenAPI inputs.
- Keyset and changefeed rule errors do NOT fail registration. The Gateway leaves the Tool out of its catalog and logs it. After registering, check the Tool is listed (`GET /v1/<package>` with a key that can see it).
- A keyset value that repeats skips rows at a page border. Use a primary key or a unique column.

### Keyset example (public)

`serving/tools/public/items_page.json`:

```json
{
  "description": "Items whose title contains q (case-insensitive), ordered by id. Each row: id, title, created_at. Paged: when truncated is true, call again with cursor = next. Parameters: q (optional text, at most 100 characters). Example: {\"q\": \"apple\"}.",
  "version": 1,
  "parameters": {
    "type": "object",
    "properties": {
      "q": { "type": "string", "maxLength": 100 }
    }
  },
  "annotations": { "readOnlyHint": true, "idempotentHint": true },
  "maxRows": 100,
  "timeoutMs": 3000,
  "pagination": "keyset:id"
}
```

`serving/tools/public/items_page.sql`:

```sql
SELECT id, title, created_at
  FROM items
 WHERE @q IS NULL OR title ILIKE '%' || @q || '%'
 ORDER BY id
```

### Changefeed example (public)

A feed lets a consumer copy your data and then fetch only changes. Here the pipeline appends one row per change to an append-only table `item_changes (pos bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, item_id uuid NOT NULL, op text NOT NULL, title text)`.

`serving/tools/public/feed_items.json`:

```json
{
  "description": "Changefeed of the items: pos, op (upsert or delete), item_id, title (null on delete). No cursor = full load from the start; store next, call again with cursor = next while truncated is true, then poll later with the stored next; limit = page size.",
  "version": 1,
  "parameters": { "type": "object", "properties": {} },
  "annotations": { "readOnlyHint": true, "idempotentHint": true },
  "maxRows": 1000,
  "timeoutMs": 5000,
  "pagination": "changefeed:pos"
}
```

`serving/tools/public/feed_items.sql`:

```sql
SELECT pos, op, item_id, title
  FROM item_changes
 ORDER BY pos
```

Gap warning: an identity or sequence value is taken at insert time, not at commit. With concurrent writers a lower `pos` can commit after a reader passed it, and that row is never delivered. This example is safe only with one writer at a time: one Source, and the writing per-item step with `"concurrencyLimit": 1` (the Host runs one Run at a time per Source, but the chunks of a Run run in parallel up to `concurrencyLimit`). Several Sources, or parallel chunks, writing the feed are concurrent writers. For concurrent writers, build the position from the transaction id and return only rows of finished transactions (`pg_current_xact_id()`, `pg_snapshot_xmin(pg_current_snapshot())`), in a function written in a migration.

### Operator example

`serving/tools/operator/item_rename.json`:

```json
{
  "description": "Rename one item. Parameters: id (uuid, required), title (new title, 1..200 characters, required). Returns id, title and affected_rows (0 = no such item, nothing changed). Example: {\"id\": \"3f2504e0-4f89-11d3-9a0c-0305e82c3301\", \"title\": \"New title\"}.",
  "version": 1,
  "parameters": {
    "type": "object",
    "properties": {
      "id": { "type": "string", "format": "uuid" },
      "title": { "type": "string", "minLength": 1, "maxLength": 200 }
    },
    "required": ["id", "title"]
  },
  "context": { "_now": "now" },
  "annotations": { "readOnlyHint": false, "idempotentHint": true, "destructiveHint": false },
  "maxRows": 1,
  "timeoutMs": 3000,
  "pagination": "none"
}
```

`serving/tools/operator/item_rename.sql`:

```sql
WITH upd AS (
  UPDATE items
     SET title = @title, updated_at = @_now
   WHERE id = @id
  RETURNING id, title)
SELECT (SELECT id FROM upd) AS id,
       (SELECT title FROM upd) AS title,
       (SELECT count(*) FROM upd) AS affected_rows
```

## Limits

The call gets the minimum of the Tool value, the caller's Plan and the Host ceiling. A Plan can only lower a limit.

| Limit | Host default | Over the limit |
|---|---|---|
| `maxRows` | 1000 rows | `truncated: true`; `next` set for paginated Tools. |
| `timeoutMs` | 5000 ms | 504 `timeout`. A value above the Host ceiling has no effect. |
| `maxBytes` | 10 MiB of `data` | Page cut after the last whole row, `truncated: true`, `next` continues there, warning `max_bytes`. If the first row alone is too big: offset/keyset/none shorten its longest texts; changefeed returns it whole. |

Set `maxBytes` on Tools that return long texts (for example 1048576). Set `maxRows` to what one page should hold.

## The answer (envelope)

Every Tool answers the same object; MCP `outputSchema` and the OpenAPI response describe it:

```json
{ "data": [ { "id": "...", "title": "..." } ], "truncated": false, "next": null,
  "datasetVersion": "...", "provenance": { "package": "example", "packageVersion": "1.0.0", "dataset": "ds_example", "sources": [] } }
```

`warnings` (`[{code, message}]`) appears only when there is one. Errors are `application/problem+json` with a stable `code` (`invalid_arguments`, `invalid_cursor`, `timeout`, ...).

## Write the description

The description is the only help an AI agent or developer gets. One plain paragraph:

1. What the Tool returns and in which order.
2. The output columns, with units and meaning of nulls.
3. Each parameter: allowed values, default, range.
4. Paging: "call again with cursor = next while truncated is true".
5. One example call as JSON: `Example: {"q": "apple"}`.
6. Limits of the data (what is not covered).

- Write it in English. Do not repeat the Tool name.
- Name other Tools by their MCP name (`example_item_get`) when you point to them.
- Put constraints in `parameters` too (`enum`, `minimum`, `maxLength`, `format`); the Gateway enforces them, the description only explains them.
- A deprecated Tool gets `[DEPRECATED] Use '<package>_<name>_v2' instead.` in front of the MCP description automatically.

## How Tools appear

- REST: `GET /v1/<package>/<tool>?q=apple` (arguments as query string; repeat a key for an array). `GET /v1/<package>` lists the Tools.
- MCP: tool `<package>_<tool>` with the same input schema; `tools/list` shows only Tools the caller's Grants allow.
- OpenAPI: `GET /v1/openapi.json` and `/v1/<package>/openapi.json`, same definitions.
- Generated Tools: for every table of the data contract the Gateway adds `<table>_list`, `<table>_get` and, with a search capability, `<table>_search`. A curated Tool with the same name wins. Do not name your Tools like that unless you mean to replace them.
- Console: a package without a `ui` section gets a generic Screen per operator Tool (form from `parameters`, result table).
- Webhooks: a Tenant can subscribe to a changefeed Tool. The Gateway watches the feed and sends a signed "feed changed" hint. You write nothing extra; just keep the feed ascending and complete.

## Semantic search parameter (`x-embed`)

A public Tool can ask the Gateway to embed a text parameter into a vector:

```json
"query": { "type": "string", "maxLength": 1000,
  "x-embed": { "into": "q_vec", "column": "passages.embedding", "model": "jina-embeddings-v3",
               "skipWhen": { "parameter": "mode", "equals": ["lexical"] } } }
```

- `@q_vec` in the SQL receives the vector. It is bound as text: write `CAST(@q_vec AS vector)`. `into` must not be a property or context key.
- `column` is `table.column` of the data contract with `physicalType: vector(1024)` (the only model, `jina-embeddings-v3`, has 1024 dimensions).
- `skipWhen` binds `NULL` instead of calling the model when another parameter has one of the values.
- Embedding costs money and has a daily token budget; when it is used up the call runs with `@q_vec = NULL` and a warning. Package tests also bind it as `NULL`. Always handle `@q_vec IS NULL` (fall back to full-text).

## Breaking changes

Details: `versioning.md`. In short:

| Change to a public Tool | Effect |
|---|---|
| Remove it | Must be `deprecated: true` in an earlier registered version (else `ToolRemoved`), and declared in `releases.breakingChanges` of the new version (else the upgrade plan blocks). |
| Add a required parameter | Declare in `releases.breakingChanges`. |
| Remove an enum value | Declare in `releases.breakingChanges`. |
| Lower `version` | Refused (`ToolVersionRegression`). |
| Remove or rename an output column, change a type | Not detected, but it breaks clients. Prefer a new Tool `<name>_v2`, deprecate the old one. |
| Add an optional parameter, add an output column, add a Tool | Not breaking. |

Removing an operator Tool also needs `deprecated: true` first. A deprecated Tool keeps working for a window (default 90 days after its version was registered), then answers 410.

## Checklist before you push

- [ ] `.json` and `.sql` pair, name `^[a-z][a-z0-9_]*$`, `<package>_<tool>` at most 64 characters.
- [ ] Every `@name` declared, every declared name used.
- [ ] One statement, no `;`, no trailing `--` comment, no schema prefix.
- [ ] Public: no writes, no `destructiveHint: true`. Operator: no `readOnlyHint: true`, returns `affected_rows`.
- [ ] Paginated public Tool: no own `LIMIT`/`OFFSET`; keyset/changefeed column first in `ORDER BY`, unique, returned.
- [ ] Description lists columns, parameters and one example call.
- [ ] One `tests/tools/<tool>.json` per read Tool (see `testing.md`).
