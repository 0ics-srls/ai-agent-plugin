# Proc-protocol (writing a class)

Read this when you write, change or test a class: the container program that does the work of one pipeline step.

## What a class is

- A git repository (or a `classes/<dir>/` folder of the package repo) with a `manifest.json` and a `Dockerfile`.
- The runner (ProcMon) clones it at the pinned commit, builds the image once, and starts one container per attempt.
- The class knows nothing about packages, Sources or Runs. It reads one JSON request on stdin and writes JSON lines on stdout. Several packages can reuse one class.
- Use protocol 1.1 for every new class. Protocol 1 (only `execute`) still runs, but the Host ignores its result data: no items, no state, no metrics, no lineage, no conformance test, no Source test.

## Repository layout

```
dp-example-fetch/
├── manifest.json      required
├── Dockerfile         required: the production image
├── Dockerfile.test    optional: build fails if the tests fail
├── .dockerignore      keep .git, virtualenvs, caches out of the image
├── README.md
├── src/ ...
└── tests/ ...
```

`Dockerfile.test` is built and run at class registration; a non-zero exit fails the build. Keep it offline (no network, no database).

## `manifest.json`

| Field | Required | Value |
|---|---|---|
| `specVersion` | yes | `"1.1"`. |
| `type` | yes | `"stdin"`. |
| `name` | yes | `^[a-z0-9-]+$`, 2 to 64 characters. Usually the repo name. |
| `version` | yes | `MAJOR.MINOR.PATCH`. |
| `description` | yes | At most 200 characters (longer fails the build). |
| `author` | no | Team or org. |
| `authentication` | no | `false`. `true` only if the class calls back to the runner (not needed for data packages). |
| `actions` | yes | Object. Must contain `execute`, `terminate`, `spec`, `check`, `run`. Each action needs an `input` JSON Schema; `description` and `output` are optional. |
| `execution` | no | `memoryLimit` (`"512Mi"`), `cpuLimit` (`"1"`), `shmSize` (`"256m"`), `timeout`. The step's `timeout` and `resources` in the package manifest override memory and CPU; set the timeout on the step, the runner does not use this one. |

Why both `execute` and `run`: the runner requires `execute`; the Host sends `run` to a 1.1 class. Make `execute` an alias of `run`. A class is 1.1 when its manifest has a `spec` action.

Minimal valid `manifest.json`:

```json
{
  "specVersion": "1.1",
  "type": "stdin",
  "name": "dp-example-detect",
  "version": "0.1.0",
  "description": "Lists the records of an example portal as catalog items (Proc-protocol 1.1).",
  "author": "your-org",
  "authentication": false,
  "actions": {
    "spec": { "description": "Return the config and output schemas.", "input": { "type": "object", "properties": {} } },
    "check": { "description": "Validate the config; reach the portal once.", "input": { "type": "object", "properties": {} } },
    "run": { "description": "Emit items not yet in state.", "input": { "type": "object", "properties": {} } },
    "execute": { "description": "Alias of run (the runner requires execute).", "input": { "type": "object", "properties": {} } },
    "terminate": { "description": "Stop and clean up.", "input": { "type": "object", "properties": {} } }
  },
  "execution": { "timeout": 600, "memoryLimit": "256Mi", "cpuLimit": "0.5" }
}
```

You may list the real params under `actions.run.input.properties`; it documents them. Do not rely on the runner to enforce `required`.

## `Dockerfile`

- `ENTRYPOINT` starts the program. No CLI arguments (only an optional `--version`).
- Read stdin, write stdout and stderr, UTF-8 everywhere. Working directory `/app` is the convention.
- Small base image. Pin dependency versions.

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY main.py .
ENV PYTHONPATH=/app/src
ENTRYPOINT ["python", "main.py"]
```

## How a class is invoked

1. The Host resolves the step `params` (see `manifest.md`) into one JSON object.
2. The runner starts the container with:
   - stdin: one line `{"_action": "<action>", "_meta": {"executionId": "<uuid>", ...}, ...params}`;
   - env: `LOG_LEVEL` (`Debug`, `Info`, `Warning`, `Error`) and `EXECUTION_ID`;
   - mounts: `/logs` (log folder of this execution) and the shared data folder at `${dataRoot}` (default `/data`).
3. The class writes zero or more `progress` lines, then exactly one `result` or one `error` line.
4. After that terminal line the runner closes stdin. The class exits on stdin EOF.
5. A `terminate` request may arrive on stdin while the class runs: stop, clean up, write a result, exit.

Request rules:

- Keys starting with `_` are reserved (`_action`, `_meta`). Your param names must not start with `_`.
- Params are exactly the resolved step `params`. Nothing else arrives: no env var per param, no input file. Files are only what you read under `/data`.
- A param whose placeholder had no value is missing. Treat missing and `null` alike.

## Actions

| Action | Host sends | Class returns in `result.data` |
|---|---|---|
| `spec` | `{}` | `{ "configSchema": {...}, "outputSchema": {...}, "protocol": "1.1" }`. Both schemas `"type": "object"`. |
| `check` | the step params (no items, no state) | `{ "ok": true }`, or an `error` line. Must not write data. |
| `run` (and `execute`) | the step params, with `state` and `items` if the step maps them | the run result below |
| `terminate` | no params | `{ "cleaned": true }` |

Where `check` is used: the operator's "Test Source" sends `check` to the class of the first 1.1 step, with that Source's config (timeout about 2 minutes). Conformance sends `check` to every 1.1 class.

## Output lines (stdout)

stdout carries only these JSON lines, one per line, each ending in `\n`. Nothing else: no logs, no prints.

```json
{"type":"progress","percent":25,"message":"Listing page 1"}
{"type":"result","data":{"items":[],"metrics":{},"checks":[]}}
{"type":"error","code":"transient_error","message":"portal answered 503","data":{"retryAfterSec":120}}
```

| Line | Fields |
|---|---|
| `progress` | `percent` (0 to 100, or `null` when unknown), `message`. Every stdout line counts as a heartbeat. |
| `result` | `data`: object. Emit once, last. |
| `error` | `code`, `message` (non-empty), optional `data`. Emit once, last. |

## Run result (`result.data` of `run`)

All fields optional; no other fields allowed.

| Field | Value | Used by the Host |
|---|---|---|
| `items` | Array of `{ "key": string 1..512 chars, "url"?: string, "meta"?: object }`. Keys unique within the result. | Only for a step with `emits: "catalog"`: new keys become catalog items. Duplicate or empty keys make the result invalid. |
| `state` | Any JSON object. | Staged per (Source, step); committed only if the Run ends clean, then sent back as `${source.state}`. |
| `metrics` | Object of name to number (flat, numbers only). | Stored. `written.ds_<name>.<table>` = rows written feeds lineage. |
| `checks` | Array of `{ "name", "passed": bool, "severity": "info" \| "warn" \| "error", "message"? }`. | Stored and shown. |

```json
{"type":"result","data":{
  "items":[{"key":"rec-1|v3","url":"https://data.example.org/r/1","meta":{"id":"rec-1","version":3}}],
  "state":{"seen":["rec-1|v3"]},
  "metrics":{"items":1},
  "checks":[{"name":"listing_reachable","passed":true,"severity":"info"}]}}
```

An ingest step's result usually has no items:

```json
{"type":"result","data":{"metrics":{"written.ds_example.records":12},"checks":[]}}
```

The Host validates a sample (every 10th item) of each result against the `outputSchema` from `spec`. A mismatch raises an alert and fails the attempt as a `system_error` with no retry. A malformed result (bad or duplicate keys, not JSON) fails the same way.

## Error codes

| `code` | Use when | Host decision |
|---|---|---|
| `config_error` | Wrong config or credentials; retrying cannot help. | Pause the Source, raise an alert, mark the chunk's items failed. No retry. The operator fixes and resumes. |
| `transient_error` | Network, timeout, rate limit, 5xx. | Retry if attempts are left. Optional `data.retryAfterSec` (integer >= 0) sets the minimum wait. |
| `system_error` | Bug, unexpected data, anything else. | Retry if attempts are left, then fail. |

`retryAfterSec` is only allowed with `transient_error`. Any other code string is treated as `system_error` (runner codes `TIMEOUT`, `STALE`, `DOCKER_ERROR`, `INTERNAL_ERROR`, `HEARTBEAT_TIMEOUT` as `transient_error`).

## Step decision table

The first matching row wins.

| Outcome of the attempt | Decision |
|---|---|
| `result` | Succeed: ingest items (if `emits`), stage state, continue. |
| `config_error` | Pause the Source; Run ends `Paused`. |
| `transient_error` or `system_error`, and attempt < `retry.maxAttempts` | Retry after backoff. |
| anything else | Fail the step and its items. The Run continues only if the step has `allowFailure: true`. |

Backoff: `fixed` waits `interval`; `exponential` waits `interval x 2^(attempt-1)`. Default interval 1 minute. Never less than `retryAfterSec`. Capped by the Host maximum (default 1 hour). No jitter.

## Exit codes

| Exit | Meaning |
|---|---|
| 0 | Success. Only after a `result` line. |
| 1 | Error, after an `error` line. |
| 2 | Input error, after an `error` line. |
| 4 | Dependency unavailable, after an `error` line. |
| 3, 137 | Set by the runner: timeout, out of memory. |

Exit non-zero without an `error` line means a crash; stderr is kept as the error.

## Logs

- Write diagnostics to `/logs/events.log` or to stderr. Never to stdout.
- Respect `LOG_LEVEL`.
- Never log params that hold secrets or the connection string.

## Writing rows (ingest classes)

- Map `"connString": "${dataset.connString}"` in a step with `db: "dataset"`. You get a semicolon-separated key=value string (`Host=...;Port=...;Database=...;Username=ds_<name>_rw;Password=...`). Convert it for your driver: for libpq-based drivers map `Host`→`host`, `Port`→`port`, `Database`→`dbname`, `Username`→`user`, `Password`→`password` and join as `key=value` with spaces. It may carry more keys (for example SSL settings): map them too, do not drop them silently.
- The role is `ds_<name>_rw`: it owns the package schema. No search path is set: always write `ds_<name>.<table>`.
- Tables come only from the package migrations. Do not create or alter tables from a class.
- Write one transaction per item. Upsert on a natural key (`INSERT ... ON CONFLICT ... DO UPDATE`) so a retry or rerun gives the same rows.
- Report `metrics` `written.ds_<name>.<table>` and list the tables in the step's `produces`.

## Conformance (run at registration)

For each 1.1 class the Host reads `tests/conformance/<step>.json` from the package (for a templated class `<step>.<value>.json`, else `<step>.json`):

```json
{ "check": { "dryRun": true }, "run": { "dryRun": true, "items": [] }, "expect": { "minItems": 0 } }
```

1. `spec` must be valid. Against the previous registered spec of the same repo, `configSchema` may only add optional properties and `outputSchema` may only add properties; nothing removed, no type changed.
2. `check` with the `check` object must return `{ "ok": true }`.
3. `run` with the `run` object must match the run-result schema and the `outputSchema`, with at least `minItems` items.
4. `run` again with the returned `state` added as `"state"` must return 0 items.

The objects are sent as written: no `${...}` is resolved, so there is no connection string and no secret. A class that writes data or calls a paid service must accept `"dryRun": true` and then open no connection, write nothing and still return a valid result. A detect class must read its cursor from a param named `state`.

## Run a class by hand

The plugin ships a script that builds the class, sends one `run` line and prints the answer; with `--db` it creates a
scratch dataset first (migrations applied as the Host does) and passes `connString`:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/template/run-class.sh" <package-dir> detect '{"csvUrl":"https://..."}'
DP_KEEP_DB=1 bash "${CLAUDE_PLUGIN_ROOT}/support/dp/template/run-class.sh" <package-dir> fetch '{"items":[...]}' --db   # keeps the db
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/template/run-class.sh" <package-dir> fetch '{"items":[...]}' --db   # 2nd run: must write 0, then removes it
```

By hand, for other actions (Git Bash on Windows: `export MSYS_NO_PATHCONV=1` and use `$(pwd -W)` instead of `$PWD`;
add `.data/` and `.logs/` to `.gitignore`, the template already does):

```bash
docker build -t dp-example-detect:dev .
mkdir -p .data .logs
echo '{"_action":"spec","_meta":{"executionId":"00000000-0000-0000-0000-000000000001"}}' \
  | docker run -i --rm -e LOG_LEVEL=Debug -e EXECUTION_ID=00000000-0000-0000-0000-000000000001 \
      -v "$PWD/.data:/data" -v "$PWD/.logs:/logs" dp-example-detect:dev
echo '{"_action":"run","_meta":{"executionId":"00000000-0000-0000-0000-000000000001"},"baseUrl":"https://data.example.org"}' \
  | docker run -i --rm -e LOG_LEVEL=Debug -e EXECUTION_ID=00000000-0000-0000-0000-000000000001 \
      -v "$PWD/.data:/data" -v "$PWD/.logs:/logs" dp-example-detect:dev
echo "exit $?"
```

Check: stdout has only JSON lines; the last is one `result` or one `error`; the exit code matches. Then run `run` again with `"state"` set to the returned state and check that `items` is empty. Run `docker build -f Dockerfile.test .` before you tag.

## Idempotency (required)

- A retry repeats the whole attempt with the same params. A rerun repeats steps for an item later. Both must give the same end state.
- Detect: same state in, same items out; with the state it returned, no items.
- Files: write to a temp name in the target folder, then rename. Overwrite your own outputs; never append.
- Database: upsert by natural key, one transaction per item.
- Object storage: put a key only if it does not exist; see `secrets-storage.md`.
- Paid calls: mark the step `costly: true` and skip work whose output already exists.
