# Testing

Read this when you add or change tests of a data package or of its classes, or when a registration fails with `PackageTestsMissing`, `PackageTestFailed`, `ContractTestFailed` or a `Conformance*` code.
Examples use package `example` (repo `dp-example`, schema `ds_example`).

## The test kinds

| Kind | Files | Who runs it | When |
|---|---|---|---|
| SQL tests | `tests/sql/*.sql` | Host, stage `PackageTests` | Every registration and upgrade |
| Tool tests | `tests/tools/*.json` | Host, stage `PackageTests` | Every registration and upgrade |
| Contract test | `serving/dataset.odcs.yaml` (no test file) | Host, stage `ContractTest` | Every registration and upgrade |
| Tool preparation | `serving/tools/**` (no test file) | Host, stage `Tools` | Every registration and upgrade |
| Conformance | `tests/conformance/<step>.json` | Host, stage `Conformance` | Every registration, for each class with protocol 1.1 |
| Class tests | `Dockerfile.test` in the class repo | Class runner (when the class image is built) | When a class version is registered |
| UI tests | `ui/src/**/*.spec.ts` | You and your CI (`ng test`) | Before you build `ui/dist` |

A package needs at least one file under `tests/sql` or `tests/tools` (`PackageTestsMissing`).

## Where package tests run

- On a first registration: in the new, empty dataset.
- On an upgrade: in a scratch schema `<schema>_pt` built from ALL your migrations, then dropped. Never on live data.
- So the data is always empty except rows your migrations `INSERT`. Each test inserts its own fixtures.
- Tests run in file-name order (`tests/sql` and `tests/tools` mixed, by file name). Each test is independent: its transaction is rolled back.

## SQL tests (`tests/sql/NNN_name.sql`)

- Run as `<schema>_rw`, `search_path = <schema>, public`, one transaction, rolled back.
- A file may hold many statements: fixtures first, the verdict last.
- Verdict: the LAST statement that returns columns must return exactly one row whose first column is boolean `true`.
- Use them for: tables and indexes exist, functions, triggers, and every operator Tool (a write cannot run in a tool test).

Test an operator Tool by copying its SQL with literals in place of `@params`:

```sql
-- tests/sql/010_item_rename.sql: item_rename with literals for @id, @title, @_now
INSERT INTO items (id, title) VALUES ('00000000-0000-4000-8000-000000000001', 'old');
WITH upd AS (
  UPDATE items
     SET title = 'new', updated_at = now()
   WHERE id = '00000000-0000-4000-8000-000000000001'
  RETURNING id, title)
SELECT (SELECT id FROM upd) AS id,
       (SELECT title FROM upd) AS title,
       (SELECT count(*) FROM upd) AS affected_rows;
-- verdict
SELECT title = 'new' FROM items WHERE id = '00000000-0000-4000-8000-000000000001';
```

When you change the Tool SQL, change this copy too.

## Tool tests (`tests/tools/<name>.json`)

```json
{
  "tool": "items_page",
  "params": { "q": "apple" },
  "expect": { "minRows": 0, "maxRows": 100 }
}
```

| Key | Required | Meaning |
|---|---|---|
| `tool` | yes | Tool name (public or operator folder). |
| `params` | no | Arguments by parameter name. |
| `expect.minRows` | no, default 0 | Fewest rows. |
| `expect.maxRows` | no, default unlimited | Most rows. |

How it runs (different from a real call):

- As `<schema>_ro` in a `READ ONLY` transaction. A Tool that writes fails here: test write Tools in `tests/sql`.
- The Tool SQL runs as written: no pagination wrapper, no `LIMIT` added, fragments at their FIRST alternative.
- A parameter missing from `params` is `NULL`. The schema `default` is NOT applied. Context parameters (`@_now`, ...) and `x-embed` vectors are `NULL`.
- The dataset is empty, so `minRows` above 0 needs rows your migrations insert.

Give every read Tool one tool test. It proves the SQL runs with typed parameters against the migrated schema.

## Contract test

The Host adds the dataset connection to a copy of `serving/dataset.odcs.yaml` and runs `datacontract test` as `<schema>_ro`. It fails when a declared table or column is missing or has another type. See `dataset-contract.md`. Nothing to write; keep the contract equal to the migrations.

## Conformance (`tests/conformance/<step>.json`)

For every pipeline step whose class speaks protocol 1.1, the Host runs the class five ways: `spec`, compatibility with the previous spec, `check`, `run`, and `run` again with the returned `state`.

```json
{
  "check": { "dryRun": true },
  "run": { "dryRun": true, "sourceId": "00000000-0000-0000-0000-000000000001", "batchId": "conformance", "packageVersion": "conformance", "items": [] },
  "expect": { "minItems": 0 }
}
```

| Key | Meaning |
|---|---|
| `check` | The input object of the `check` action. Must report ok. |
| `run` | The input object of the `run` action. Its result must match the run-result schema with at least `expect.minItems` items. |
| `expect.minItems` | Default 0. |

- File name: `<step>.json` (the `step` name in `pipeline[]`). For a templated class (`...${source.config.x}...`) the Host first looks for `<step>.<value>.json`, then `<step>.json`.
- Missing file for a 1.1 class: `ConformanceConfigMissing`. Protocol 1 classes are skipped.
- The second `run` with the returned `state` must produce 0 items (`ConformanceSecondRunNotEmpty`): your class must remember what it already did.
- The classes run for real. Give inputs that touch nothing external and cost nothing: `dryRun: true`, empty `items`, a replay base URL.

## Class tests

Each class repo has a `Dockerfile.test`. When the class is built, its runner builds this image and runs it; a non-zero exit fails the class.

```dockerfile
FROM python:3.12-slim
WORKDIR /src
COPY requirements-dev.txt requirements.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
ENTRYPOINT ["python", "-m", "pytest", "-q"]
```

Use the same idea for other languages (`dotnet test`, `npm test`). Keep tests offline and fast.

## Rule: no paid calls in any test

Tests never call paid services (LLM, OCR, embedding APIs). Reason: tests run on every registration, upgrade and CI build; each paid call costs money and makes the result non-deterministic.

How to keep it so:

| Where | Do |
|---|---|
| Class code | Put each paid client behind an interface or a factory parameter. Production `main` injects the real client; tests inject a fake that returns fixed answers. |
| Recorded answers | Save one real model answer as a JSON fixture ("cassette") once, by hand, and replay it in tests. Never re-record in CI. |
| Class inputs | Support `dryRun: true`: count the work, call nothing. Use it in conformance files. |
| Secrets in tests | Do not pass real API keys to test containers. A missing key must make a test fail fast, not call the API. |
| HTTP sources | Point `baseUrl` at a local replay server or fixture files. |
| Package tests | SQL and tool tests never reach a model: `x-embed` vectors are `NULL`. Write fixture vectors in SQL (`array_fill(0::real, ARRAY[1024])::vector`). |
| Quality checks with real models | Run them by hand as an evaluation script outside the test suite, with a cost cap. |

## Run package tests locally

`/dp:dp-validate` runs them all, with the Host's own code: the migrations as the Host applies them, every SQL test,
every Tool test (with `PREPARE` of each Tool), the contract test and the conformance of each class:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh" .
```

What it does not cover: the upgrade rules against a registered version (read the upgrade plan, `/dp:dp-register`).

## Run UI tests

```bash
cd ui && npm ci && npm test
```

Stub the Host with `createPackageContext` and `createStubTools` from `@olx/package-ui-sdk/testing` (see `package-ui.md`). A Tool call that is not stubbed rejects with `tools.call not stubbed: <tool>`.

## Checklist

- [ ] At least one file in `tests/sql` or `tests/tools`.
- [ ] One tool test per read Tool; one SQL test per operator Tool.
- [ ] Each SQL test inserts its own rows and ends with a one-row boolean verdict.
- [ ] SQL does not depend on schema `default` values (`COALESCE(@p, ...)`).
- [ ] A conformance file per 1.1 class step, with `dryRun` or empty inputs.
- [ ] No test calls a paid API or needs a real API key.
