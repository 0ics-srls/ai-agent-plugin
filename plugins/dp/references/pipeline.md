# Pipeline (how a package runs)

Read this when you design the steps of a package, decide what each step reads and writes, or debug why a step did or did not run.

## Words

| Word | Meaning |
|---|---|
| Source | One configured instance of a Source type, created by an operator (for example one portal URL). Config is validated against the type's `configSchema`. |
| Run | One pass of the pipeline for one Source. |
| Step | One entry of `pipeline[]`. Each attempt of a step is one container of its class. |
| Item | One unit of work found by the detect step (for example one document). Stored in the catalog per Source. |
| Catalog | The Host's list of items per Source, deduplicated by item `key`. |
| State | A JSON cursor a class returns per (Source, step) and gets back next Run. |
| Chunk | `chunkSize` items handed together to one attempt of a per-item step. |

## Shape of a pipeline

```
Run start ─► source-level steps (once) ─► catalog ─► chunks ─► per-item steps (per chunk, in order) ─► finalize
```

- Source-level steps (`perItem` absent or `false`) run once per Run, in manifest order.
- Per-item steps (`perItem: true`) run for each chunk, in manifest order. Chunks run in parallel up to the strictest `concurrencyLimit`.
- All source-level steps must come before all per-item steps.
- The manifest order is the only dependency. `dependsOn` is reserved and must stay `null`.

Typical package:

| Step | Kind | Does | Writes |
|---|---|---|---|
| `detect` | source-level, `emits: "catalog"` | Lists what exists at the origin; returns new items and a new state. | nothing (items go to the Host) |
| `fetch` | per-item | Downloads each item into the Source folder. | files under `${dataRoot}/dp-<name>/${source.id}/raw` |
| `transform` | per-item | Parses and normalizes files. | files under `.../out` |
| `ingest` | per-item, `db: "dataset"` | Writes rows. | dataset tables (list them in `produces`) |

Fewer steps are fine: a detect step plus one per-item step that fetches and ingests is the minimum useful pipeline.

## Detect, catalog, items

1. The detect class gets `"state": "${source.state}"` (absent on the first Run) and returns `items` plus a new `state`.
2. The Host inserts each item whose `key` is new for this Source. Known keys are ignored. A known key whose item `Failed` comes back only per `catalog.retryFailed`: `never` (default), `newUrlOnly` (the `url` changed), `always`.
3. The Run then takes the Source's pending items (stage `Discovered`, oldest first, at most 5000 by default) and splits them into chunks.

Item key rules:

- The class builds the key. Make it stable and unique per Source: same thing at the origin, same key.
- Build it from the fields named in `catalog.noveltyKey`, joined by `|` in that order (for example `noveltyKey: "id|version"`, key `rec-1|3`). A new version at the origin then becomes a new item.
- At most 512 characters. Unique within one result.
- Put what later steps need in `meta` (and the download address in `url`). Per-item steps receive `{ key, url, meta }` through `${items}`.

Item stages: `Discovered` → `Running` → `Done`, or `Failed` (with error code and message). A failed item is not retried in later Runs unless `retryFailed` lets it back in or an operator reruns it.

## State

- Staged when a step returns `state`. Committed only when the Run ends clean: Run succeeded, every chunk succeeded, no failed item. Otherwise dropped, and the next Run starts from the old state.
- Why: a Run that lost items must find them again next time.
- So a detect class must be safe to run again with an old state: it will see the same items again, and the catalog ignores known keys.
- Operators can view, set or reset state per (Source, step).

## Starting Runs

There is one way to start a Run; three modes use it.

| Mode | Started by | Source-level steps | Items | Commits state |
|---|---|---|---|---|
| Normal | operator "Run now", or a schedule | yes | pending items | yes, if clean |
| Backfill | operator, with a given `state` and `maxItems` | yes, with that state | pending, at most `maxItems` new | no |
| Rerun | operator, one item key and a `fromStep` | no | that one item | no |

- One Run at a time per Source. Starting another while one runs is refused.
- Schedules are set by operators per Source: an interval in seconds (no cron). They are not in the manifest.
- A disabled or paused Source does not run. A `config_error` from any class pauses the Source; the operator fixes the config or secret and resumes.

## Reruns and lineage

- A rerun repeats the per-item steps of one item from `fromStep` on. `fromStep` must be a per-item step. Costly steps may repeat in a rerun.
- The Host records which tables each step wrote (from `produces` and the `written.ds_<name>.<table>` metrics of 1.1 classes).
- The rerun planner answers "this table is wrong, what do I rerun?": the first step that `produces` the table and every step after it, in manifest order.
- So: list every table a step writes in its `produces`, and make every step safe to run again (see `proc-protocol.md`, "Idempotency").

## Step attempts

- Each attempt is one container. The Host records it with a hash of its params (not the params).
- Outcome rules are in `proc-protocol.md` ("Step decision table"): `config_error` pauses, `transient_error`/`system_error` retry while attempts are left, then fail.
- `timeout` on the step limits one attempt. `heartbeatMaxSeconds` fails an attempt that writes nothing to stdout for that long: emit `progress` lines.
- `costly: true` on a per-item step: an item that already completed the step is skipped in Normal and Backfill Runs.
- A failed step fails its items. The Run continues past it only with `allowFailure: true`.

Run end states: `Succeeded` (not every chunk failed), `Failed`, `Paused` (after `config_error`), `Cancelled`. All are final; a paused Run does not resume, the next Run starts fresh.

## Class pinning and upgrades

- At registration every `class` ref (a tag or a SHA) is resolved to a commit SHA, built once and frozen. A moving branch name is refused.
- A Run pins the package version, the manifest and every class SHA when it starts. A Run already started finishes on its version after an upgrade.
- New Runs use the latest `Ready` package version.
- To ship a class fix: commit, tag the class repo (new tag, never move an old one), change the ref in `dataplatform.json`, raise the package `version`, register the new version. Nothing picks up a new class version by itself.
- A 1.1 class must stay compatible with its previous spec (only add optional config properties and output properties); see `proc-protocol.md`, "Conformance".

## Where data lives

| Data | Place | Who writes |
|---|---|---|
| Working files | `${dataRoot}/dp-<name>/${source.id}/...` (shared folder mounted in every class container, default `/data`) | classes |
| Catalog, state, Runs, attempts | Host control database | Host only |
| Dataset rows | Postgres schema `ds_<name>` | classes of steps with `db: "dataset"` |
| Published files | S3-compatible bucket (see `secrets-storage.md`) | a publish class |

Working folder rules:

- Put every path of a Source under `${dataRoot}/dp-<name>/${source.id}/`. Other Sources and packages use other folders.
- `workspace.retention: "keep"` (default): files stay. `"ephemeral"`: the Source folder is deleted after a clean Run and kept after a failed or paused one. Deleting a Source deletes its folder in both modes.
- With `ephemeral`, every later step and rerun must not need files from an earlier Run. Re-processing is driven by the catalog, not by files on disk.

Dataset writes:

- The step declares `"db": "dataset"` and maps `"connString": "${dataset.connString}"`.
- The connection uses the role `ds_<name>_rw`, which owns the package schema. Readers (tools, contract tests) use `ds_<name>_ro`.
- The connection sets no search path: qualify every table as `ds_<name>.<table>`.
- Tables and columns come only from `schema/migrations/*.sql`. Migrations are additive (create, add, insert; no drop, rename, type change, update or delete) and each new file must be safe to run twice.
- How to write rows: `proc-protocol.md`, "Writing rows".

## Checklist for a new pipeline

1. One source-level detect step with `emits: "catalog"`, class on protocol 1.1, param `"state": "${source.state}"`.
2. Item key = `noveltyKey` fields joined by `|`; `catalog.noveltyKey` set.
3. Per-item steps share one `chunkSize`; each maps `"items": "${items}"`.
4. Paths under `${dataRoot}/dp-<name>/${source.id}/`.
5. The ingest step has `db: "dataset"`, `connString`, and `produces`.
6. Every step has `timeout` and `retry`; long steps have `heartbeatMaxSeconds` and emit progress.
7. Every 1.1 class has `tests/conformance/<step>.json`; writing or paid classes support `dryRun`.
