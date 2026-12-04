---
description: "Register a data package on a Data Platform (the local dev stack or a real one), or upgrade a registered one through its upgrade plan, and read the stage results. Use when the user says register, publish the package, upgrade the package, deploy the package, or why did registration fail."
---

## Prerequisites
- If not read this session: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md`
- `/dp:dp-validate` ended with `RESULT: PASSED` on the commit you will register.
- On failure: `${CLAUDE_PLUGIN_ROOT}/support/dp/references/troubleshooting.md`; for upgrades: `${CLAUDE_PLUGIN_ROOT}/support/dp/references/versioning.md`.

## What the Host needs
- The package in a GitHub repo `https://github.com/<org>/dp-<name>`, with `<org>` on the Host's allow list
  (`DP_ALLOWED_ORG` on the dev stack). On the dev stack only, also a local folder: `local:<folder>`, where `<folder>`
  is a folder of `DP_PACKAGES_DIR` (see "Local folder" below). A real platform refuses `local:`.
- A ref: a tag `v<version>` (always, on a real platform), or a branch or commit (dev stack only, for tries). A
  `local:` source needs no ref.
- A private repo: the Host's git token must read it (`DP_GIT_TOKEN` on the dev stack).
- A user with role `operator`, or `admin` when the package has a `ui` section.
- Dev stack: the contract-test class set (`DP_CONTRACT_TEST_GIT_URL`, `_REF`, `_ORG` in `.env`). Without it every
  registration fails at stage contractTest; ask the platform team which repo and ref to use.

## Steps

### 1. Release the commit
```bash
# version in dataplatform.json raised (higher than the version registered now), validate passed, committed
git tag v<version> && git push origin main v<version>
```
Never move or delete a pushed tag. A fix is a new version and a new tag.

### 2. First registration, or upgrade?
New package name on this Host: REGISTER (step 3). Already registered (Console, Balíky): UPGRADE (step 4). The plain
register call refuses a higher version of a registered package (stage manifest, `UpgradeRequiresPlan`): every new
version of a registered package goes through the upgrade plan.

### Local folder (dev stack only)
For tries before you push: the dev stack mounts `DP_PACKAGES_DIR` (in `~/.dp-dev-stack/.env`, read-only) and registers
`local:<folder>` = `DP_PACKAGES_DIR/<folder>`. The Host stores the folder content as a git commit (files your
`.gitignore` lists are left out); the same content is the same commit. Register it like a git repo (step 3, source
`local:<folder>`, ref empty in the Console, `"ref":"local"` in the API); a later change is a new version, through the
upgrade plan (step 4, the plan keeps `local:<folder>`). Change no file between showing the plan and confirming it: the
confirm then fails with `ShaMismatch`, plan again. Release a real version from git, with a tag (step 1).

### 3. Register
**Console** (Slovak): Platforma > Balíky > **Registrovať balík**. Git URL repozitára = `https://github.com/<org>/dp-<name>`,
Git ref = `v<version>` (for `local:<folder>`: leave Git ref empty), **Registrovať**. The dialog lists the stages live. Success: the version is **Pripravený** (Ready).

**API** (scripts, agents). On the dev stack the client `platform-agent` (secret `PLATFORM_AGENT_SECRET` in
`~/.dp-dev-stack/.env`) has the needed role. Read the secret into a variable; never echo it.
```bash
val() { grep -E "^$1=" ~/.dp-dev-stack/.env | tail -1 | cut -d= -f2-; }   # reads one line of .env, prints nothing
DP_KEYCLOAK_PORT=$(val DP_KEYCLOAK_PORT); DP_CONSOLE_PORT=$(val DP_CONSOLE_PORT)
KC=http://localhost:$DP_KEYCLOAK_PORT/realms/dataplatform/protocol/openid-connect/token
API=http://localhost:$DP_CONSOLE_PORT
TOKEN=$(curl -s -d grant_type=client_credentials -d client_id=platform-agent --data-urlencode "client_secret=$(val PLATFORM_AGENT_SECRET)" "$KC" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -s -X POST "$API/api/cdm/packages" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"gitUrl":"https://github.com/<org>/dp-<name>","ref":"v<version>"}'
# 202 {"registrationId":"...","statusUrl":"/api/cdm/packages/registrations/..."}; 409 = a registration of it is running
curl -s "$API/api/cdm/packages/registrations/<registrationId>" -H "Authorization: Bearer $TOKEN"
# poll every 15 s until "outcome" is "succeeded" or "failed"; the first start builds the class images (minutes)
```
The token lives 5 minutes: get a new one when a call answers 401.

### 4. Upgrade
**Console**: Balíky > the package > **Upgrade**, Git ref = `v<version>`, **Zobraziť plán** (show plan). Read the plan
with the user: Nové migrácie (new migrations), Pridané / Odstránené nástroje (added / removed Tools), Zásadné zmeny
(breaking changes) with the release notes, and every rule verdict. Breaking changes need the box *Rozumiem rizikám*.
Then **Potvrdiť upgrade** (confirm). The plan expires: plan again if it does.

**API**:
```bash
curl -s -X POST "$API/api/cdm/packages/<name>/upgrade-plan" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"ref":"v<version>"}'
# 200 = the plan (id, from, to, newMigrations, addedTools, removedTools, breakingChanges, breakingChangeNotes, verdicts)
# 422 = refused: issues[] (code, message, details). Fix and tag a new version.
curl -s -X POST "$API/api/cdm/packages/<name>/upgrade-plan/<planId>/confirm" -H "Authorization: Bearer $TOKEN"
# 202 {"registrationId", "statusUrl"}: poll as in step 3. 410 = plan expired.
```
Show the user the plan and get their yes before you confirm: confirming changes a serving package.

### 5. Read the result
- `succeeded`: the new version serves. Its Tools are on the Gateway (`/v1`, `/mcp`) for tenants with access.
- `failed`: `failedStage` and `error` name the FIRST issue of the failed stage only. Get them all with
  `dp-validate.sh` on the same commit. Look the code up in `references/troubleshooting.md`, fix, raise the version,
  tag again. Stages, in order: checkout, manifest, staticChecks, classes, conformance, migrations, contractTest, tools,
  packageTests, compile, ui, publish, switch.

## Typical failures
| Stage: error | Cause, fix |
|---|---|
| checkout: `Only https:// git URLs` / org not allowed | URL form or org not on the allow list (`DP_ALLOWED_ORG`). |
| checkout: ref not found | The tag was not pushed: `git push origin v<version>`. |
| checkout: `could not read Username for 'https://github.com'` | The repo does not exist, or it is private and the Host has no token for it (`DP_GIT_TOKEN`). |
| manifest: version not higher | Raise `version`, tag again. |
| manifest: `UpgradeRequiresPlan` | The package is registered: a new version goes through the upgrade plan (step 4). |
| checkout: `No folder '<folder>' with a dataplatform.json` | `local:<folder>` is not a folder of `DP_PACKAGES_DIR` with a `dataplatform.json`. |
| checkout: `Local package sources are not enabled` | `local:` works only on the dev stack (Development). Push and register the git URL. |
| tools: `ToolNotServable` | The Gateway would not serve that Tool (name, reserved parameter, keyset order, pagination, duplicate MCP name). The message names the rule; `/dp:dp-validate` shows it too. |
| classes: build failed / clone failed | The class `Dockerfile` or `Dockerfile.test` fails, or the repo is private without a token. |
| contractTest: class not configured | Dev stack without `DP_CONTRACT_TEST_GIT_URL` / `_REF`: ask the platform team for them. |
| ui: `UiRequiresAdmin` | Register as a user with role `admin`. |
| Stuck `running` for long | First build of class images; `docker compose logs procmon-worker` on the dev stack. |

## Do not
- Start Runs of a package that calls paid services without the user's yes.
- Unregister or drop data (Console, Odregistrovať, Zmazať dáta) unless the user asks for exactly that.
