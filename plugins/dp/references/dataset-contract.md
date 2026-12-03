# Dataset contract

Read this when you write or change `serving/dataset.odcs.yaml`, or when a registration fails with `ContractFileMissing`, `OdcsInvalid`, `ContractTestFailed` or an upgrade plan with `TableRemoved`, `ColumnRemoved`, `ColumnTypeChanged`.
Examples use package `example` (repo `dp-example`, schema `ds_example`).

## What it is

`serving/dataset.odcs.yaml` describes the tables your package serves: names, columns, types, licence and search capabilities. It is an ODCS v3.2.0 document (Open Data Contract Standard) plus a few platform properties.

- Path: the `dataset.contract` value in `dataplatform.json`. Pattern `^[a-z0-9_./-]+\.odcs\.ya?ml$`. Its folder is also the folder of `tools/`.
- The Host reads it at registration, tests it against the real dataset, builds generated Tools from it and keeps it for upgrade checks.

## Required fields

| Field | Value | Note |
|---|---|---|
| `apiVersion` | `v3.2.0` | Required by ODCS. |
| `kind` | `DataContract` | Required by ODCS. |
| `id` | `urn:dataplatform:<schema>` | Required by ODCS. Use this form (`urn:dataplatform:ds_example`). |
| `version` | SemVer string | Required by ODCS. The contract's own version; raise it when the contract changes. It need not equal the package version. |
| `schema` | list of tables | Platform rule: at least one table, no table twice (`OdcsInvalid`). |
| `schema[].name` | string | Required by ODCS. |
| `schema[].properties[].name` | string | Required by ODCS. |

Add these too (all real packages have them): `name`, `status: active`, `description.purpose`, `description.usage`, `description.limitations`, `schema[].physicalName`, `schema[].description`, and per column `logicalType` and `physicalType`.

## Match the tables

| Rule | Reason |
|---|---|
| `physicalName` = the table name created by your migrations (no schema prefix). | The contract test looks the table up in your schema. |
| Every declared column exists in that table. | The contract test fails (`ContractTestFailed`). |
| `physicalType` = the Postgres type, spelled as below. | Checked by the contract test; compared on upgrade. |
| `primaryKey: true` on the key column(s). | Generated `<table>_get` uses it. |
| `required: false` on nullable columns you want to document as optional. | Descriptive. |

Type spellings used by working packages:

| Postgres column | `physicalType` | `logicalType` |
|---|---|---|
| `uuid` | `uuid` | `string` |
| `text` | `text` | `string` |
| `integer` / `bigint` / `smallint` | `integer` / `bigint` / `smallint` | `integer` |
| `numeric(10,2)` | `numeric(10,2)` | `number` |
| `real`, `double precision[]` | `real`, `double precision[]` | `number`, `array` |
| `boolean` | `boolean` | `boolean` |
| `date` | `date` | `date` |
| `timestamptz` | `timestamptz` | `timestamp` |
| `jsonb` | `jsonb` | `object` |
| `tsvector` | `tsvector` | `string` |
| `vector(1024)` | `vector(1024)` | `array` |

- You may leave out internal tables, and internal columns of a declared table (hashes, operator notes): generated Tools serve only the declared columns. A column you leave out is not part of the promise, and you may serve it later by adding it. Every declared table gets public generated Tools (`<table>_list`, `<table>_get`), visible to Tenants whose Grant covers them. Declare what you are ready to serve.
- On an upgrade a declared table or column can never disappear and its `physicalType` can never change. `releases.breakingChanges` does not unblock this. Add a new column or table instead.
- No package uses ODCS `quality` rules. On a first registration the dataset is empty, so a rule that needs rows would fail. Leave `quality` out.

## Platform properties (`customProperties`)

ODCS `customProperties` is a list of `{ property, value }`. The platform profile checks these names:

| Property | Where | Value | Effect |
|---|---|---|---|
| `license` | root | licence id, e.g. `cc-by-4.0`, `proprietary` | Documents the licence (see "Licence"). |
| `provenanceColumns` | root | list of column names | Names your provenance columns. |
| `search` | table | `fts`, `vector` or `none` | Adds the generated `<table>_search` Tool. |
| `ftsField` | table | column name (a `tsvector`) | Required with `search: fts`. |
| `ftsConfig` | table | text search config name, default `simple` | Must match the config the `tsvector` was built with. Only with `search: fts`. |
| `embeddingField` | table | column name (a `vector(N)`) | Required with `search: vector`. |
| `versioning` | table | `none` or `scd2` | Declares history rows. |
| `largeValue` | column | `true` | Generated Tools never return or filter this column (multi-MB texts); curated Tools and export keep it. |
| `references` | root, table or column | `{ dataset, field, identifierScheme? }` or a list of them | Metadata link to a field of another package (`dataset` = that package name). Not used in execution. |

Identifiers in these values match `^[a-z_][a-z0-9_]*$`.

## Licence

- The licence that the platform enforces is in `dataplatform.json`: every entry of `sources[]` must have at least one `licenses[]` item. Only then is the dataset "licensed".
- A Grant with visibility `Public` needs a licensed dataset (`PublicGrantWithoutLicences`). Without licences your Tools can only be granted as `Internal`.
- Repeat the licence in the contract (`customProperties: license`) and explain limits in `description.limitations`. Use a short licence id (SPDX where possible, e.g. `CC-BY-4.0`, `PDDL-1.0`; the Host does not check it, it shows it).

## What the Host does with it

1. `StaticChecks`: parses the YAML, validates it against the official ODCS v3.2.0 JSON Schema and the platform profile, checks tables and `references`, and checks every `x-embed` column is a `vector(N)` column of the contract.
2. `ContractTest`: adds a server entry named `ds` (type `postgres`, the Host's database, your schema) to a copy of the contract, then runs `datacontract test` on it as `<schema>_ro`. Do not write `servers` yourself; the Host adds the right one.
3. Generated Tools: built from the tables and capabilities.
4. Upgrade plan: compares the old and new table and column lists and types.

## Minimal valid example

Matches the migration `CREATE TABLE IF NOT EXISTS items (id uuid PRIMARY KEY, title text NOT NULL);`.

```yaml
apiVersion: v3.2.0
kind: DataContract
id: urn:dataplatform:ds_example
name: Example items
version: 1.0.0
status: active
description:
  purpose: Items collected from the example source.
  usage: Read through the Tools of the example package.
  limitations: Sample data only.
customProperties:
  - property: license
    value: cc-by-4.0
schema:
  - name: items
    physicalName: items
    description: One item.
    properties:
      - name: id
        logicalType: string
        physicalType: uuid
        primaryKey: true
      - name: title
        logicalType: string
        physicalType: text
```

## Example with search and a large column

```yaml
schema:
  - name: items
    physicalName: items
    description: One item.
    customProperties:
      - property: search
        value: fts
      - property: ftsField
        value: search_vector
    properties:
      - name: id
        logicalType: string
        physicalType: uuid
        primaryKey: true
      - name: body
        logicalType: string
        physicalType: text
        required: false
        customProperties:
          - property: largeValue
            value: true
      - name: search_vector
        logicalType: string
        physicalType: tsvector
```

The migration needs `search_vector tsvector GENERATED ALWAYS AS (to_tsvector('simple', title)) STORED` (or the config you name in `ftsConfig`).

## Checklist

- [ ] `apiVersion`, `kind`, `id`, `version` present; `id` is `urn:dataplatform:<schema>`.
- [ ] Every table and column exists in the migrated schema with that `physicalType`.
- [ ] No `servers`, no `quality`.
- [ ] `search: fts` has `ftsField`; `search: vector` has `embeddingField`.
- [ ] Licences set in `dataplatform.json` `sources[].licenses` (and mirrored as `license`).
- [ ] Nothing removed or retyped compared with the registered version.
