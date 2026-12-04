# Troubleshooting registration and upgrade

Read this when a package registration or an upgrade plan fails, or before you register, to know what each error means and how to fix it.

## Where to look

| Place | What it shows |
|---|---|
| Console, Platform, Packages | Every version with its status; a `Failed` version shows `<failed stage>: <error>`. |
| Console, Register dialog | The live stage list of the attempt: stage, outcome, message. |
| Console, Upgrade dialog | The plan: new migrations, added/removed Tools, breaking-change notes, and every rule verdict. |
| Console, package History | The lifecycle events (upgraded, upgrade failed, unregistered). |
| `GET /api/cdm/packages/registrations/{id}` | `outcome` (`running`, `succeeded`, `failed`), `failedStage`, `error`, `stages[]` (`ordinal`, `stage`, `outcome` `passed`/`failed`/`skipped`, `durationMs`, `message`). |
| `GET /api/cdm/packages/{name}` | All versions: `status`, `failedStage`, `error`, `resolvedSha`. |
| `GET /api/cdm/packages/{name}/events` | The same events as History. |

All `/api/cdm/...` calls need a platform login token with the role `operator` or `admin`.

Important: a failed stage reports only its FIRST problem (`<Code>: <message>`). Fix it and other problems of the same stage may appear next. Run the local checks first to see them all at once.

## How a registration runs

Stages run in this order; the first failure stops the attempt and undoes the started stages (the new schema is dropped, the stored UI is deleted).

`checkout` → `manifest` → `staticChecks` → `classes` → `conformance` → `migrations` → `contractTest` → `tools` → `packageTests` → `compile` → `ui` → `publish` → `switch` (upgrade only).

Statuses of a version:

| Status | Meaning |
|---|---|
| `Registering` | An attempt is running. Another registration of the same package is refused until it ends. |
| `Ready` | Serving: its Tools, UI and Source types are live. One per package. |
| `Failed` | The attempt failed. The row stays as history and does not block a new attempt. |
| `Disabled` | Switched off by an operator; can be enabled again. |
| `Superseded` | An older version replaced by an upgrade. Runs already started finish on it. |
| `Retired` | Unregistered. Data is kept unless an admin dropped it. |

## Fix loop

1. Fix the package in git.
2. Raise `version` in `dataplatform.json` and push a NEW tag. Never move or reuse a tag: the platform pins the commit it saw.
3. Register again (first time) or plan an upgrade (package already registered).

For a package that is already `Ready`, always use the upgrade plan (`POST /api/cdm/packages/{name}/upgrade-plan`, then `.../confirm`). It runs the upgrade rules; a plain register call of a higher version skips them and fails later with less clear errors.

## Before any stage: the submit call

`POST /api/cdm/packages` with `{ "gitUrl": "...", "ref": "..." }` answers `400` when:

| Error text | Fix |
|---|---|
| `Only https:// git URLs are accepted.` | Use `https://github.com/your-org/dp-example`. |
| `The host '<h>' is not allowed; only github.com is.` | Host the package on github.com. |
| `The organisation '<org>' is not in the allow-list.` | Use an organisation the platform operator allows. |
| `The git URL must have the form https://github.com/<org>/<repo>.` | No sub-path, no `/tree/...`. `.git` at the end is fine. |
| `The git URL must not carry a query or fragment.` / `... must not contain credentials.` / `... must not name a port.` | Plain URL only. |
| `The git ref may only contain letters, digits, '.', '_', '-' and '/' and must not start with '-'.` | Use a tag such as `v0.1.0`. |

There is no upload: the platform only reads from git. A private repository works only if the operator gave the platform a read token for it.

## Errors by stage

### checkout

| Error | Cause | Fix |
|---|---|---|
| `GitUrlRejected: ...` | URL fails the rules above. | See the submit table. |
| `CheckoutFailed: git clone failed ...` | Repo missing, private without access, or typo. | Check the URL; ask for read access. |
| `CheckoutFailed: ...` (ref not found) | Tag/branch/SHA does not exist on the remote. | Push the tag. |
| `ShaMismatch: The ref now resolves to ..., not to the confirmed ...` | The tag moved between the upgrade plan and confirm. | Never move tags. Plan again. |

### manifest

| Error | Cause | Fix |
|---|---|---|
| `ManifestMissing` | No `dataplatform.json` at the repo root. | Add it at the root. |
| `ManifestInvalid: dataplatform.json violates the schema at <pointer>.` | JSON Schema error at that JSON pointer (one issue per pointer). | Fix that field. |
| `HostApiUnsupported` | `hostApi` is not `"1"`. | Set `"hostApi": "1"`. |
| `DatasetSchemaMismatch: dataset.schema must be 'ds_...'` | Schema is not `ds_` + name with `-`→`_`. | Use the value from the message. |
| `MigrationsDirMissing` | The migrations folder has no `.sql`. | Add `0001_init.sql`. |
| `ContractFileMissing` | `dataset.contract` file missing. | Fix the path. |
| `DuplicateStep` | Two steps share a name. | Rename one. |
| `LocalClassMissing` | `./classes/<dir>` has no `manifest.json`. | Add it or fix the path. |
| `ClassUrlRejected: ...` | A step class points to a non-github.com host or a non-allowed organisation. | Use an allowed github.com organisation. |
| `UnknownTemplateVariable` | A `${...}` the Host does not know. | Use only documented variables. |
| `SecretNotDeclared` | `${secret.X}` used but `X` not in the step `secrets`. | Declare it. |
| `DatasetConnStringWithoutDb` | `${dataset.connString}` without `db: dataset`. | Add `"db": "dataset"`. |
| `ItemsOutsidePerItem` | `${items}` in a step that is not `perItem`. | Move it or set `perItem: true`. |
| `UnknownConfigKey` / `NoSourceTypeForConfig` | `${source.config.k}` with no Source type property `k`. | Add `k` to a `configSchema`. |
| `TemplatedClassNotEnumerable` | Class template key is not a string `enum`. | Make it `"type": "string", "enum": [...]`. |
| `ExpansionTooLarge` | Template expands to more than 32 classes. | Fewer enum values. |
| `WorkspaceOutsideSourceFolder` | `workspace.retention: ephemeral` and a `${dataRoot}` path outside `${dataRoot}/dp-<name>/${source.id}`. | Keep paths inside that folder. |
| `UiElementPrefix` / `DuplicateUiId` / `UiSourceTabType` | UI element not `dp-<name>-...`, duplicate id/element, or tab names an unknown Source type. | Fix the `ui` section. |
| `VersionAlreadyRegistered` | This version is already `Ready`/`Disabled`. | Raise `version`. |
| `DowngradeNotSupported` | Version is lower than the registered one. | Raise `version`. |
| `RegistrationInProgress` | Another attempt of the package runs. | Wait. |

### staticChecks

| Error | Cause | Fix |
|---|---|---|
| `ToolInvalid: Tool JSON does not match tool/1.json at: <pointers>` | Tool file breaks the Tool schema. | Fix the fields. |
| `ToolInvalid` (name, missing `.sql`, missing `.json`, same name in public and operator) | File pairing or naming. | `serving/tools/<public\|operator>/<name>.json` + `<name>.sql`, name `^[a-z][a-z0-9_]*$`. |
| `ToolParamMissingInSchema: SQL uses @x which is neither a schema property nor a context key.` | SQL parameter not declared. | Add it to `parameters.properties` or `context`. |
| `ToolParamUnusedInSql: 'x' is declared but SQL never uses @x.` | Declared but unused. | Use it or remove it. |
| `ToolParamAmbiguous` | Same name in properties and context. | Rename one. |
| `FragmentUndefined` / `FragmentUnused` | `{{name}}` and `fragments` do not match. | Make them match. |
| `ToolEmbedInvalid` | `x-embed.column` is not a `vector(N)` column of the contract with the model's N. | Fix the column or type. |
| `PermissionToolMissing` | `ui.permissions` `tools:<glob>` matches no Tool. | Fix the glob. |
| `ContractFileMissing` / `OdcsInvalid: Data contract is invalid at: <pointers>` | ODCS file missing or invalid (ODCS 3.2.0 + platform profile), no table, or a table twice. | Fix the contract. |
| `MigrationOrder` / `MigrationForbidden` / `MigrationNotAdditive` | Migration file name or statement breaks the rules. | See `database-migrations.md`. |
| `UiRequiresAdmin` | Package has a `ui` section and the caller is not `admin`. | An admin must register it. |
| `UiFileMissing` / `UiTooLarge` | `ui.entry`/`ui.styles` file missing, or `ui/dist` over the size limit (default 5 MiB). | Commit the built `ui/dist`; make it smaller. |

### classes

Every step class is pinned to a commit and built as a container image by the class runner (ProcMon). A pinned class is reused, never rebuilt.

| Error | Cause | Fix |
|---|---|---|
| `ClassRefUnresolved: Step 's': the ref 'r' of <url> could not be resolved to a commit` | Tag not pushed, or repo not readable. | Push the tag; check access. |
| `ClassRegistrationFailed: Class <name> (<steps>) failed in ProcMon with ManifestInvalid: ...` | Class `manifest.json` is invalid (for example `description` over 200 characters). | Fix the class manifest; new class tag. |
| `... with TestsFailed: Tests failed (exit code N) ...` | The class has a `Dockerfile.test` and it failed. | Make the class tests pass in a clean container. |
| `... with DockerBuildFailed: ...` | Image build failed, or `manifest.json` missing in the class folder. | Build the Dockerfile locally. |
| `... with GitOperationFailed` / `Timeout` (30 min default) / `ProcMonRequestFailed` | Clone, slow build or runner problem. | Retry; report to the operator if it repeats. |

### conformance

Runs only for classes that speak protocol 1.1 (have a `spec` action). Needs `tests/conformance/<step>.json` (templated class: `<step>.<value>.json` or `<step>.json`) with `{ "check": {...}, "run": {...}, "expect": { "minItems": N } }`.

| Error | Cause | Fix |
|---|---|---|
| `ConformanceConfigMissing: Step 's' uses a protocol 1.1 class but the package has no tests/conformance/s.json.` | File missing or not valid JSON. | Add it. |
| `ConformanceSpecInvalid` | `spec` result breaks the spec-result schema. | Fix the class. |
| `ConformanceIncompatible: configSchema: property 'p' was removed.` (also `changed type`, `newly required`; `outputSchema` removed/changed) | New class build narrows the previous class's spec. | Only add optional config properties and new output properties. |
| `ConformanceCheckFailed` | `check` failed or did not report `ok=true`. | Fix `check` or its params. |
| `ConformanceOutputMismatch` | `run` result breaks the schema or the class `outputSchema`, or fewer items than `minItems`. | Fix the class or the expectation. |
| `ConformanceSecondRunNotEmpty: the second run with the returned state still produced N items` | `run` with the returned `state` must yield 0 items. | Make the state make the next run empty. |
| `ConformanceRunFailed` | An action timed out (10 min default) or returned an invalid error code. | Fix the class. |

### migrations

| Error | Cause | Fix |
|---|---|---|
| `MigrationFailed: Migration <file>:<line> failed: <Postgres message>` | Postgres refused a statement (syntax, missing object, `cannot change return type of existing function`, `CONCURRENTLY` in a transaction). | Reproduce on a local Postgres 17 with `vector`. |
| `DatasetOwnedByOtherPackage` | A registered package already owns that schema. | Pick another package name. |
| `unexpected error: MigrationHashMismatchException` | An already applied migration file was changed or removed. | Restore it; add a new file. |
| `unexpected error: SchemaNotOwnedException` | Upgrade of a schema the platform does not record for this package. | Ask the operator. |

### contractTest

The data contract is tested with `datacontract-cli` (pinned 1.2.9, `datacontract test`) against the migrated, still empty schema as the read role. `vector(N)` columns are checked for presence only.

| Error | Cause | Fix |
|---|---|---|
| `ContractTestFailed: <check>: <reason>` | Contract and real tables differ (missing table/column, wrong type, a quality rule fails on empty tables). | Make the contract match the migrations. |
| `ContractTestUnavailable: The contract-test class ... failed (CONTRACT_INVALID: ...)` | `datacontract` could not read the contract. | Validate the YAML with `datacontract lint`/`test` locally. |
| `ContractTestUnavailable` (not configured / could not be registered / timed out) | Platform side. | Report to the operator. |

### tools

| Error | Cause | Fix |
|---|---|---|
| `ToolPrepareFailed: Tool 't': <Postgres message>` | The Tool SQL does not `PREPARE` on the migrated schema (public Tools as the read role, operator Tools as the write role). | Fix the SQL or the migration. |
| `ToolPrepareFailed: ... a public tool must not modify data (read-only transaction)` | A public Tool writes. | Make it an operator Tool. |
| `ToolInvalid: Tool 't': ...` | A parameter type the binder cannot map. | Use supported JSON Schema types. |
| `ToolAnnotationConflict` | Public Tool with `destructiveHint: true`, or operator Tool with `readOnlyHint: true`. | Remove the hint. |
| `ToolVersionRegression` | Tool `version` lower than the registered one. | Raise it. |
| `ToolRemoved: Tool 't' (version n) was removed without being deprecated first.` | A Tool of the registered version is gone. | Ship one version with `"deprecated": true` first. |

### packageTests

| Error | Cause | Fix |
|---|---|---|
| `PackageTestsMissing` | No `tests/sql/*.sql` and no `tests/tools/*.json`. | Add one. |
| `PackageTestFailed: Package test 'f' failed: <reason>` | See `database-migrations.md`, section tests/sql. Tests run on an empty dataset. | Do not expect live rows. |
| `PackageTestFailed: ... invalid tool test file` / `tool not found: t` | Bad tool test JSON or wrong Tool name. | Fix the file. |
| `MigrationFailed: ... failed in the scratch dataset` | On upgrade, migrations are replayed in `<schema>_pt`; a schema-qualified name or other difference breaks them. | Do not schema-qualify. |

### compile

| Error | Cause | Fix |
|---|---|---|
| `CompileInvalidPipeline` | The pipeline cannot be compiled (for example per-item steps with different `chunkSize`), or the version minor/patch is above 999. | Same `chunkSize` on all per-item steps. |
| `CompileConfigSchemaInvalid` | A Source type `configSchema` is not a valid schema. | Fix it. |
| `CompileSecretNotDeclared` / `CompileDatasetNotAllowed` / `CompileItemsInSourceStep` / `CompileUnknownConfigKey` | Same causes as the manifest-stage variants. | Same fixes. |
| `CompileCatalogStepInvalid` | `emits: catalog` on a per-item step, on more than one step, or on a protocol 1 class. | One source-level step, protocol 1.1 class. |

### ui, publish, switch

| Error | Cause | Fix |
|---|---|---|
| `UiAlreadyStored` / `UiTooLarge` / `UiStorageRejected` | UI of this version already stored, too big, or rejected. | New version; smaller `ui/dist`. |
| `UiStorageNotConfigured` | Platform side. | Report to the operator. |
| `SwitchConflict` | Another registration changed the version during the upgrade. | Plan again. |

### Generic failures

| Error | Meaning |
|---|---|
| `unexpected error: <ExceptionType>` | A platform or Postgres fault outside the rules. Read the type name; report it if it is not covered above. |
| `cancelled` / `host restarted` | The attempt was interrupted. Register again. |

## Upgrade plan failures

`POST /api/cdm/packages/{name}/upgrade-plan` with `{ "ref": "v0.2.0" }` (optional `gitUrl`). It runs `checkout`, `manifest`, `staticChecks` and the upgrade rules. It changes nothing. Answers:

| Answer | Meaning |
|---|---|
| `200` plan with `id`, `state: Pending`, `verdicts[]` (`Ok`/`Warn`) | Confirm within 1 hour: `POST .../upgrade-plan/{id}/confirm` → `202` with the registration status URL. |
| `422` `{ "issues": [ { "kind": "Block", "code", "message", "details": [...] } ] }` | Blocked; every rule is listed with details. |
| `404` | No such package registered. |
| `409` | A registration of the package is running. |
| Confirm `410 PlanExpired` / `409 AlreadyConfirmed` / `409 PlanNotConfirmable` / `403 UiRequiresAdmin` | Plan again / already done / cancelled or used / an admin must confirm a version with a `ui` section. |

Block codes:

| Code | Fix |
|---|---|
| `RegistrationCheckFailed` (`The new version failed the <Stage> check.`, details list the issues) | Fix those issues (tables above). |
| `PackageNameMismatch` | The ref holds another package; use the right repo. |
| `NotAnUpgrade` | Package not registered yet: register it instead. |
| `SameVersionRegistered` / `DowngradeNotSupported` / `RegistrationInProgress` | Raise `version` / raise `version` / wait. |
| `UndeclaredBreakingChange` | A public Tool was removed, got a new required parameter, or lost an enum value. Add `releases.breakingChanges["<new version>"] = { "message": "..." }`. |
| `TableRemoved` / `ColumnRemoved` / `ColumnTypeChanged` | Contract tables and columns may only grow; declaring a breaking change does not help. |
| `MigrationHashChanged` / `MigrationRemoved` / `MigrationOutOfOrder` / `MigrationNotAdditive` / `MigrationForbidden` / `MigrationNotIdempotent` | See `database-migrations.md`, section Upgrades. |
| `SourceConfigInvalid` | Existing Sources no longer validate against the new `configSchema`. Only add optional properties. |
| `SourceTypeRemoved` | A Source type that still has Sources was removed. Keep it. |
| `RuleFailed` | A rule crashed; report it. |

A confirmed plan can still fail in the later stages (`classes` to `switch`); the plan then shows `Failed` and the old version keeps serving. New migration files that already ran stay applied and journalled: never edit them, fix forward with another new file.
