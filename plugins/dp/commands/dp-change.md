---
description: "Change a data package: add or change a pipeline step (class), a Tool, a migration, the data contract, a secret, or an operator Screen — with the rules that keep a registered package upgradable. Use when the user says add a step, add a tool, new column, new table, migration, change the package, or new version."
---

## Prerequisites
- If not read this session: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md`
- Is the package registered anywhere already? (ask, or check the Console). If yes, also read
  `${CLAUDE_PLUGIN_ROOT}/support/dp/references/versioning.md` first: the changes below then have upgrade rules.

## Steps

### 1. Find the change and its page
| The user wants | Edit | Read first |
|---|---|---|
| A new pipeline step (fetch more, transform, embed, publish files) | `classes/<step>/` (copy `classes/fetch` as a start), a `pipeline[]` entry, `tests/conformance/<step>.json` | `references/proc-protocol.md`, `references/pipeline.md` |
| A step needs a key or a paid service | step `secrets`, params `${secret.NAME}`, a `dryRun` path | `references/secrets-storage.md` |
| A step publishes files | Host object storage, immutable keys | `references/secrets-storage.md` |
| A new table or column | NEXT `schema/migrations/NNNN_<what>.sql`, `serving/dataset.odcs.yaml` | `references/database-migrations.md`, `references/dataset-contract.md` |
| A new reader question | `serving/tools/public/<name>.json` + `.sql`, `tests/tools/<name>.json` | `references/serving-tools.md` |
| An operator action or list | `serving/tools/operator/`, then the Screen or the generic form | `references/serving-tools.md`, `references/package-ui.md` |
| Change a Tool's output or parameters | the Tool, its `version` +1 | `references/serving-tools.md`, `references/versioning.md` |
| Remove or rename anything public | a NEW Tool / column, keep the old one deprecated, a release note | `references/versioning.md` |

### 2. Rules that are checked (break one and registration or the upgrade fails)
- A migration file that is registered never changes, and is never renamed or deleted. Add the next number.
- Migrations are additive: no `DROP`, no `RENAME`, no type change, no `DELETE`/`UPDATE` of data, no `TRUNCATE`.
  Repeatable: `IF NOT EXISTS`, `CREATE OR REPLACE`. No schema prefix. Only the allowed shapes (no view, grant,
  extension, sequence, `DO` block): `references/database-migrations.md`, rule 2.
- Every table and column the contract lists exists with that `physicalType` (contract test). Keep the contract
  complete: readers only learn about what it lists.
- A Tool's `version` never goes down; raise it when parameters, output or behaviour change.
- Removing a public Tool, a table, or a column is breaking: `releases.breakingChanges["<new version>"]` with a
  message the operator reads in the upgrade plan.
- A class `configSchema` may only gain optional properties; its `outputSchema` may only gain properties.
- A new step's class speaks proc-protocol 1.1, has `tests/conformance/<step>.json` with `dryRun`, and returns 0 items
  on a second run with its own state.
- Pipeline order: all source-level steps first, then per-item steps.

### 3. Make the change
Smallest change that does it. Copy the nearest existing file (a Tool, a class, a test) and edit it; keep names in the
package's style. Add the test with the change, not after.

### 4. Version
Registered package: raise `version` in `dataplatform.json` — patch for a fix, minor for something added,
major for a breaking change (plus its release note). Not registered yet: leave it.

### 5. Validate
```bash
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh" <package-dir>
```
Until `RESULT: PASSED`. Then commit, and `/dp:dp-register` (an upgrade for a registered package: read the plan).
