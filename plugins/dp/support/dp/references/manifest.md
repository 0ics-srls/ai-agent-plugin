# Manifest (`dataplatform.json`)

Read this when you write or change `dataplatform.json`, the file at the root of a data package that tells the Host what the package is and how its pipeline runs.

## Rules that apply to the whole file

- The Host checks the file against its JSON Schema (2020-12). `"$schema": "https://schemas.dataplatform.0ics.ai/dataplatform/1.json"` names that schema; it is an identifier, not a download. To check the file, run `/dp:dp-validate`.
- Unknown keys are errors (`additionalProperties: false`) at the top level, in each step, in `catalog`, `dataset`, `workspace` and `releases`. Do not add keys this page does not list.
- There is no `schedules`, `secrets`, `classes` or `tools` key at the top level. Schedules are set by the operator; secrets are declared per step; classes are referenced per step; tools are found by file path.
- After the schema, the Host runs semantic checks (listed below). A registration fails on the first failed stage and reports every issue of that stage.

## Top-level fields

| Field | Required | Value |
|---|---|---|
| `$schema` | no | The schema URL above. |
| `name` | yes | Package name. See "Name rules". |
| `version` | yes | Semver `MAJOR.MINOR.PATCH`. Minor and patch at most 999, major at most 2000 (the version becomes a workflow version number). Each registration needs a higher version than the last; downgrades are refused. |
| `hostApi` | yes | Always the string `"1"`. |
| `sources` | yes | Array, at least 1. Where the data comes from and under which licence. Not the runtime Sources (those are created by operators). |
| `sourceTypes` | no | The kinds of Source an operator can create, each with a config form. Needed as soon as a step uses `${source.config.*}`. |
| `pipeline` | yes | Array of steps, at least 1. See "Steps". |
| `catalog` | no | How detected items are remembered. Add it when a step has `emits: "catalog"`. |
| `dataset` | yes | Where the package's database schema, migrations and data contract live. |
| `workspace` | no | Retention of the per-Source working folder. |
| `ui` | no | Prebuilt UI (custom elements). Only if the package ships `ui/dist/`. |
| `releases` | no | Operator notices for breaking changes, per version. |

## Name rules

- Pattern `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`: lowercase kebab-case, starts with a letter, no double or trailing dash.
- At most 40 characters. `ui` and `registrations` are reserved.
- The name derives other names, so pick it once:
  - dataset schema `ds_<name with - replaced by _>` (name `example` gives `ds_example`, `my-data` gives `ds_my_data`);
  - database roles `ds_<...>_rw` (writes) and `ds_<...>_ro` (reads);
  - UI element prefix `dp-<name>-`;
  - per-Source folder `${dataRoot}/dp-<name>/<source id>`.
- Convention: the git repository is `dp-<name>`, the manifest `name` has no `dp-` prefix (repo `dp-example`, name `example`).

## `sources[]`

| Field | Required | Value |
|---|---|---|
| `title` | yes | Non-empty text naming the origin of the data. |
| `path` | no | URL of the origin. |
| `email` | no | Contact. |
| `licenses` | no | Array (at least 1 if present) of `{ "name", "path"?, "title"? }`; `name` is required, for example `cc-by-4.0`. |

## `sourceTypes[]`

| Field | Required | Value |
|---|---|---|
| `key` | yes | `^[a-z][a-z0-9-]*$`, unique in the package. |
| `title` | no | Label in the operator console. |
| `configSchema` | yes | A JSON Schema 2020-12 object schema (`"type": "object"`). The console renders the Source form from it and the Host validates the config against it. |
| `x-ui` | no | Form hints: `order` (array of property names); `labels` and `help` (property name to text) are also used. |

Config rules:

- `default` values of top-level properties are filled in when a Source is saved or read. A value that is present (also `null`, `0`, `false`, empty) is never replaced.
- Mark a credential with `"x-secret": true` on a top-level property. It is stored encrypted, shown masked as `********`, never gets a default, and is scrubbed from Source test messages. Only top-level properties can be secret. See `secrets-storage.md`.
- A templated class (see "Class references") needs the property it uses to be `"type": "string"` with an `enum` in every Source type that declares it.
- On an upgrade a Source type must not be removed and existing Source configs must stay valid: add only optional properties.

## Steps (`pipeline[]`)

The order of the array is the order of execution. There is no other dependency mechanism.

| Field | Required | Value |
|---|---|---|
| `step` | yes | `^[a-z][a-z0-9_-]{0,39}$`, unique in the pipeline. |
| `class` | yes | The class to run. See "Class references". |
| `params` | no | Object sent to the class as its input. Values may contain `${...}` placeholders. See "Param templates". |
| `perItem` | no | `true`: the step runs once per chunk of items. Absent or `false`: once per Run (source-level step). |
| `chunkSize` | no | Integer at least 1, default 1. Only with `perItem: true`. All per-item steps of a package must use the same value. |
| `concurrencyLimit` | no | Integer at least 1. The strictest limit of all per-item steps applies to the whole fan-out. |
| `emits` | no | Only `"catalog"`: the step's result `items` enter the catalog. Must be source-level. At most one step per package. Its class must speak proc-protocol 1.1. |
| `retry` | no | `{ "type": "fixed" \| "exponential", "maxAttempts": n >= 1, "interval": ISO 8601 duration }`. Interval default 1 minute. `maxAttempts` counts the first attempt. |
| `timeout` | no | ISO 8601 duration, for example `PT30M`. Set it: the class manifest timeout is not used by the runner. |
| `allowFailure` | no | `true`: the Run goes on when this step fails. |
| `heartbeatMaxSeconds` | no | Integer. An attempt silent on stdout longer than this fails. |
| `costly` | no | `true` for paid work: a per-item step is not repeated for an item that already completed it, except in an explicit rerun. |
| `resources` | no | `{ "maxMemoryMbytes": >= 64, "cpuLimit": > 0, "shmSize": "256m" }`. Memory and CPU are passed to the runner; `shmSize` is accepted but not passed on yet (set `execution.shmSize` in the class manifest instead). |
| `produces` | no | Tables the step writes, `ds_<name>.<table>`. Used for lineage and the rerun planner. |
| `allowedHosts` | no | Hosts the class calls (`example.org`, `*.example.org`). Declared only: the runtime does not enforce it yet. |
| `secrets` | no | Host secret names, `^[A-Z][A-Z0-9_]*$` (2 to 64 characters). Required for every `${secret.NAME}` the step uses. |
| `db` | no | Only `"dataset"`. Required for `${dataset.connString}`. |
| `dependsOn` | no | Reserved. Must be `null` or absent. |

Ordering rules (checked at compile):

- All source-level steps come first, then all per-item steps. A source-level step after a per-item step is an error.
- Usually: one source-level `detect` step with `emits: "catalog"`, then per-item steps (fetch, transform, ingest).

## Class references

A `class` is one of two forms:

| Form | Example | Meaning |
|---|---|---|
| External | `git:github.com/your-org/dp-example-fetch@v0.1.0` | Repository on GitHub at a tag or a 40-hex commit SHA. Optional subfolder: `git:github.com/your-org/repo/sub/dir@v0.1.0`. |
| Local | `./classes/fetch` | Folder `classes/<dir>/` inside the package repository, with its own `manifest.json` and `Dockerfile`. Pinned to the package commit. |

Rules:

- Host must be `github.com`. The org must be on the Host's allow-list (an operator setting); otherwise registration fails.
- The ref must not be a moving name: `main`, `master`, `HEAD`, `latest`, `develop` are refused. Use a tag or a commit SHA.
- At registration the ref is resolved to a commit SHA and the class is built once and frozen. A pinned class is never rebuilt: to change a class, push a new tag, change the ref, raise the package `version` and register again.
- Templated repository: `git:github.com/your-org/dp-example-${source.config.site}@v1.0.0` builds one class per `enum` value of `site` (at most 32 combinations). Each Source runs the class of its own value.

## Param templates

Placeholders are written `${...}` (not `{{...}}`). The Host replaces them when it starts an attempt.

| Placeholder | Value | Allowed in |
|---|---|---|
| `${source.id}` | Source id (UUID string). | any step |
| `${source.config.<key>}` | Value of a top-level config property (also secret ones, decrypted). Nested paths like `a.b` are refused. | any step; `<key>` must be declared by a Source type |
| `${source.state}` | The state the class returned last time for this Source and step, or nothing. | any step |
| `${batch.id}` | Run id (string). | any step |
| `${package.version}` | Package version the Run is pinned to. | any step |
| `${dataRoot}` | Shared data folder path inside the class container (default `/data`). | any step |
| `${items}` | The chunk's items: array of `{ "key", "url", "meta" }`. | `perItem: true` only |
| `${dataset.connString}` | Postgres connection string for the role `ds_<name>_rw`. | `db: "dataset"` only |
| `${secret.<NAME>}` | Host secret value. | only if `<NAME>` is in the step's `secrets` |

How values are substituted:

- A string that is exactly one placeholder keeps the JSON type of the value: `"items": "${items}"` becomes an array, `"limit": "${source.config.limit}"` a number.
- A string with text around placeholders is text: `"dir": "${dataRoot}/dp-example/${source.id}/raw"`. Each placeholder there must be a scalar with a value, or the attempt is rejected.
- A top-level param whose placeholder has no value (for example `${source.state}` on the first Run, or an unset config key) is left out of the input. The class must treat a missing key and `null` the same.
- Only the placeholders above exist. An unknown one fails registration. No expressions, no defaults, no filters.
- Keep params that hold secrets out of logs and output; see `secrets-storage.md`.

## `catalog`

| Field | Required | Value |
|---|---|---|
| `noveltyKey` | yes | Field names joined by `\|`, for example `id\|version`. Names the item fields that make up an item key. |
| `retryFailed` | no | `never` (default), `newUrlOnly` (retry a failed item when it comes back with a different `url`), `always`. |

The Host deduplicates items by their `key` per Source. The class builds the key; `noveltyKey` documents what the key is made of. Build the key from the same fields in the same order.

## `dataset`

| Field | Required | Value |
|---|---|---|
| `schema` | yes | Must equal `ds_<name with - replaced by _>`. |
| `migrations` | yes | Folder with at least one `.sql` file, usually `schema/migrations`. Files `NNNN_name.sql`, additive only. |
| `contract` | yes | Path to the ODCS data contract, ending `.odcs.yaml` or `.odcs.yml`, usually `serving/dataset.odcs.yaml`. The file must exist. |

## `workspace`

| Field | Value |
|---|---|
| `retention` | `keep` (default): the per-Source folder `${dataRoot}/dp-<name>/<source id>` is kept. `ephemeral`: it is deleted after a clean Run (Run succeeded, every chunk succeeded, no failed item) and kept after a failed or paused Run. |

With `ephemeral`, every param that contains `${dataRoot}` must start with `${dataRoot}/dp-<name>/${source.id}` and contain no `..` segment, or registration fails.

## `ui` (summary)

Required inside `ui`: `hostUiApi` (`"1"`), `entry` (path to the built module, for example `ui/dist/main.js`), `menu`. Optional: `styles`, `screens`, `widgets`, `sourceTabs`, `permissions`. Every label needs at least `sk` and `en` text. Every `element` must start with `dp-<name>-`, ids are unique per list, at most one screen is `default`, and each `sourceTabs[].sourceTypes` entry must be a declared Source type key. Registering a package with `ui` needs the admin role.

## `releases`

`releases.breakingChanges` maps a version to `{ "message", "upgradeDeadline"?: "YYYY-MM-DD", "scopedImpact"? }`. An upgrade that removes a public Tool, adds a required Tool parameter or removes an enum value is refused unless the new version is listed here.

## Semantic checks (after the schema)

| Check | Error when |
|---|---|
| hostApi | not `"1"` |
| Step names | a name is used twice |
| Dataset | `schema` is not `ds_<name>`; migrations folder has no `.sql`; contract file missing |
| Placeholders | unknown placeholder; `${dataset.connString}` without `db: "dataset"`; `${secret.X}` with X not in `secrets`; `${items}` in a source-level step; `${source.config.k}` with no Source type declaring `k` |
| Config use | a step uses source config but there are no `sourceTypes` |
| Local class | `./classes/<dir>/manifest.json` missing |
| Templated class | template key not an `enum` string in every Source type that declares it; more than 32 classes |
| Workspace | `ephemeral` and a `${dataRoot}` path outside the Source folder |
| UI | element prefix, duplicate ids, unknown Source type in a tab |
| Compile | source-level step after a per-item step; per-item steps with different `chunkSize`; more than one `emits` step; `emits` step that is per-item or whose class is not protocol 1.1; invalid `configSchema`; version part above 999 |

Other registration stages also check the package files: at least one package test (`tests/sql/` or `tests/tools/`), a conformance file `tests/conformance/<step>.json` for every step whose class speaks protocol 1.1 (see `proc-protocol.md`), the tools, the contract and the migrations.

## Complete small example (valid)

Package repo `dp-example`, two classes in their own repos. Needs `schema/migrations/0001_init.sql` creating `records`, `serving/dataset.odcs.yaml`, at least one test, and `tests/conformance/detect.json` plus `tests/conformance/ingest.json`.

```json
{
  "$schema": "https://schemas.dataplatform.0ics.ai/dataplatform/1.json",
  "name": "example",
  "version": "0.1.0",
  "hostApi": "1",
  "sources": [
    {
      "title": "Example open data portal",
      "path": "https://data.example.org/",
      "licenses": [{ "name": "cc-by-4.0", "title": "Creative Commons Attribution 4.0" }]
    }
  ],
  "sourceTypes": [
    {
      "key": "portal",
      "title": "Example portal",
      "configSchema": {
        "type": "object",
        "properties": {
          "baseUrl": { "type": "string", "default": "https://data.example.org" },
          "apiToken": { "type": "string", "x-secret": true }
        }
      },
      "x-ui": { "order": ["baseUrl", "apiToken"] }
    }
  ],
  "pipeline": [
    {
      "step": "detect",
      "class": "git:github.com/your-org/dp-example-detect@v0.1.0",
      "params": {
        "baseUrl": "${source.config.baseUrl}",
        "apiToken": "${source.config.apiToken}",
        "state": "${source.state}"
      },
      "emits": "catalog",
      "retry": { "type": "exponential", "maxAttempts": 3, "interval": "PT5M" },
      "timeout": "PT10M"
    },
    {
      "step": "ingest",
      "class": "git:github.com/your-org/dp-example-ingest@v0.1.0",
      "perItem": true,
      "chunkSize": 1,
      "concurrencyLimit": 2,
      "db": "dataset",
      "params": {
        "items": "${items}",
        "baseUrl": "${source.config.baseUrl}",
        "apiToken": "${source.config.apiToken}",
        "connString": "${dataset.connString}",
        "sourceId": "${source.id}",
        "batchId": "${batch.id}"
      },
      "retry": { "type": "fixed", "maxAttempts": 2, "interval": "PT2M" },
      "timeout": "PT30M",
      "heartbeatMaxSeconds": 300,
      "produces": ["ds_example.records"]
    }
  ],
  "catalog": { "noveltyKey": "id|version", "retryFailed": "newUrlOnly" },
  "dataset": { "schema": "ds_example", "migrations": "schema/migrations", "contract": "serving/dataset.odcs.yaml" }
}
```

Why it passes: name `example` gives schema `ds_example`; every `${source.config.*}` key is declared; `${items}` and `${dataset.connString}` sit in a per-item step with `db: "dataset"`; the one `emits` step is source-level and first; the only per-item step sets the chunk size.
