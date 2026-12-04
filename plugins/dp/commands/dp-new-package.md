---
description: "Create a new data package from the shipped template (detect + fetch classes, a migration, a data contract, public and operator Tools, tests, an operator Screen) and adapt it to the user's data. Use when the user says new data package, create a package, scaffold a dp-, or wants to bring a new data type to the Data Platform."
---

## Prerequisites
- If not read this session: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md`
- Read `${CLAUDE_PLUGIN_ROOT}/support/dp/references/pipeline.md` and `${CLAUDE_PLUGIN_ROOT}/support/dp/references/manifest.md` before step 3.

## What it does
Copies a package that already passes every registration check, then changes it, one part at a time, into the user's
package. You never start from an empty folder: you always edit something that works, and validate after each part.

## Steps

### 1. Ask only about the data
Ask the user (one message, plain words; skip what they already said):
1. What data, from where? (the origin: a URL, an API, files; its licence)
2. How do you know something new or changed appeared? (a list page, a feed, a file hash, a date)
3. One unit of work = one what? (a file, a document, a page, a day)
4. What do readers ask? (the 2-5 questions the public Tools answer: "list X by Y", "what changed since")
5. What does an operator need to see or do in the Console? (none, a list, a correction)
6. Does any step need a key or a paid service? (LLM, embeddings, a paid API)
7. Name of the package (lowercase kebab-case, for example `city-budgets`) and the GitHub org of its repo.

Never ask about the Host, the protocol or the file layout: those are fixed.

### 2. Copy the template
```bash
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/template/new-package.sh" <name> <target-dir> <github-org>   # name the folder dp-<name>
cd <target-dir> && git init -b main
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh" . --quick
```
The repo name is `dp-<name>`. The template is a CSV package: `detect` emits the file when its hash changes, `fetch`
upserts the rows into `records` and logs each change in `record_changes`; Tools `records_page` (keyset paging) and
`records_changes` (changefeed); operator Tools `records_admin_list`, `record_set_note`; Screen `dp-<name>-records`.

### 3. Adapt, part by part (validate after each)
Do these in order. After each one: `dp-validate.sh . --quick`; after 3c and 3d the full run.

a. **Manifest** (`dataplatform.json`): `sources` (title, origin URL, licence), the Source type `configSchema` (what
   an operator types to create a Source), `allowedHosts`. Ref: `references/manifest.md`.
b. **Tables**: replace `schema/migrations/0001_init.sql` (still unregistered: you may rewrite it) and
   `serving/dataset.odcs.yaml` to match it, column by column. Ref: `references/database-migrations.md`,
   `references/dataset-contract.md`.
c. **detect** (`classes/detect/src/detect.py`): how new items are found; the item `key` and `catalog.noveltyKey`;
   `state` so a second run emits nothing; a `dryRun` path without network. Ref: `references/proc-protocol.md`.
d. **fetch** (and more per-item steps if needed, `/dp:dp-change`): idempotent writes, one transaction per item.
   Paid calls behind `dryRun`, keys as Host secrets (`references/secrets-storage.md`).
e. **Tools**: one per reader question; descriptions an AI agent can act on. Ref: `references/serving-tools.md`.
   Names: the Gateway already generates `<table>_list` and `<table>_get` for every contract table, and a Tool with
   that name silently replaces it: never name yours like that. Consumers see `<name>_<tool>` on MCP, so do not
   repeat the package name (package `airports`: `page`, `changes`, `by_iata`, not `airports_page`).
f. **Tests**: `tests/sql`, `tests/tools`, `tests/conformance`, class unit tests. Ref: `references/testing.md`.
g. **UI**: keep, change, or delete `ui/` and the `ui` block (without it the Console shows a generic form per operator
   Tool). Ref: `references/package-ui.md`.
h. **README.md** of the package: what it serves, the Source config, the Tools.

Remove every template leftover the package does not use (a table, a Tool, a test):
`grep -rnE "records|record_changes|record_set_note|example\.org" .` lists them.

### 4. Done when
- `dp-validate.sh .` ends with `RESULT: PASSED`.
- The classes ran once for real on a small Source (only free sources; ask before any call that costs money), and a
  second time writing nothing: `${CLAUDE_PLUGIN_ROOT}/support/dp/template/run-class.sh`, see `references/proc-protocol.md`
  ("Run a class by hand"). Feed the `items` of the detect result to the next step; `--db` for a `db: dataset` step.
- First commit. Then `/dp:dp-register`.
