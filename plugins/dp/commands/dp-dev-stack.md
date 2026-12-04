---
description: "Start, stop, reset or check a local Data Platform in docker (Console, Gateway, class runner, Postgres, Keycloak, MinIO) to validate and register data packages. Use when the user says dev stack, local platform, start the Data Platform, or a dp-* command needs one."
---

## Prerequisites
- If not read this session: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md`
- Docker with compose v2 (Docker Desktop on Windows and macOS; Docker Engine on Linux), and bash (Git Bash on Windows).
- The page of the stack: `${CLAUDE_PLUGIN_ROOT}/support/dp/dev-stack/README.md` (services, ports, settings). Read it once.

## What it gives
A whole Data Platform on 127.0.0.1: the Console at http://localhost:54771, the Gateway at http://localhost:54760,
login through Keycloak at http://localhost:54791. Data stays in docker volumes of the compose project `dp-dev`.

## Steps

### 1. The images
The stack needs four images (names in `.env`: `DP_IMAGE_REGISTRY`, `DP_VERSION`, `PROCMON_IMAGE_REGISTRY`, `PROCMON_VERSION`):
`dataplatform-api`, `dataplatform-gateway`, `procmon-api`, `procmon-worker`.
```bash
docker image ls --format '{{.Repository}}:{{.Tag}}' | grep -E 'dataplatform-(api|gateway)|procmon-(api|worker)'
```
None found: ask the user where the images come from (a registry the platform team gave them, and whether
`docker login <registry>` is needed). No public release exists yet. Never guess a registry host.

### 2. The stack folder (once)
The stack lives in `~/.dp-dev-stack`, outside the plugin (the plugin folder is replaced on update).
```bash
D=~/.dp-dev-stack
mkdir -p "$D" && cp -Rn "${CLAUDE_PLUGIN_ROOT}/support/dp/dev-stack/." "$D/"
cd "$D" && ./init-env.sh --org <github-org-of-the-package>
```
`init-env.sh` writes `.env` with fresh random secrets and never overwrites an existing one. It prints the Console user;
the password is `PLATFORM_ADMIN_PASSWORD` in `.env`. Never print `.env` and never show a secret in chat: tell the user
which line to look at.

Then set in `$D/.env` (edit those lines only; ask the user only for what you cannot tell):
- `DP_IMAGE_REGISTRY`, `DP_VERSION`, `PROCMON_IMAGE_REGISTRY`, `PROCMON_VERSION`: where the images of step 1 are.
  Step 1 listed `localhost/dataplatform/...:1.0.0` and `localhost/procmon/...:1.0.32`: keep the defaults.
- `DP_GIT_TOKEN`: only if the package repo is private (a GitHub token with read access). Ask the user to paste it into
  the file themselves.
- `DP_CONTRACT_TEST_GIT_URL`, `DP_CONTRACT_TEST_REF`, `DP_CONTRACT_TEST_ORG`: the contract-test class the platform team
  names. Empty = EVERY registration on this stack fails at stage contractTest: the stack can then not bring a
  package to Ready. /dp:dp-validate is not affected (it ships its own contract checker). There is no public default yet.
- Linux: `DP_CLASS_HOST=172.17.0.1` and `DP_BIND=172.17.0.1` (class containers reach Postgres and MinIO through the
  docker bridge).
- `DP_PACKAGES_DIR`: the folder that holds the user's package folders (for example the parent folder of the package
  repo), to register one as `local:<folder>` without pushing. Default `./packages` in `$D`. After a change:
  `docker compose up -d cdm-api`.
- `JINA_API_KEY`: optional; without it Tools with `x-embed` answer without semantic ranking.

When the plugin was updated, compare `${CLAUDE_PLUGIN_ROOT}/support/dp/dev-stack/` with `$D/` (except `.env`) and copy the newer files.

### 3. Up, check, down
```bash
cd ~/.dp-dev-stack
docker compose up -d                       # first start: 1-3 minutes
docker compose ps                          # every service "healthy" or "exited (0)" for the one-shot ones
curl -s http://localhost:54771/api/cdm/health   # {"status":"ok",...,"version":"..."}
docker compose logs --tail 50 <service>    # when one is not healthy
docker compose down                        # stop, keep the data
docker compose down -v                     # stop and DELETE all data (packages, datasets, logins). Ask first.
```
One-shot services that must end `exited (0)`: `keycloak-config`, `minio-init`, `db-grants`, `procmon-git-token`.
`procmon-worker` shows just `Up` (it has no health check).

### 4. Tell the user
```
Local Data Platform is up.
  Console   http://localhost:54771   user <PLATFORM_ADMIN_USERNAME>, password: PLATFORM_ADMIN_PASSWORD in ~/.dp-dev-stack/.env
  Gateway   http://localhost:54760   REST /v1, MCP /mcp (needs an API key: Console, Prístup > Tenanti: a tenant, then its key)
  The Console is in Slovak: Balíky = Packages, Registrovať balík = Register package, Pripravený = Ready, Zdroje balíkov = Sources.
Next: /dp:dp-validate, then /dp:dp-register.
```

## Typical failures
| Symptom | Fix |
|---|---|
| `pull access denied` / `manifest unknown` | The image names in `.env` do not exist locally or in the registry. Step 1. |
| Port already in use | Change the `DP_*_PORT` in `.env`; for `DP_KEYCLOAK_PORT` or `DP_CONSOLE_PORT` run `docker compose up -d --force-recreate keycloak-config` after it. |
| Console login loops or says invalid redirect | `.env` ports changed after the first start: `docker compose up -d --force-recreate keycloak-config`. |
| Registration stage classes: git clone fails | Private repo without `DP_GIT_TOKEN`, or the org is not `DP_ALLOWED_ORG`. Set it, then `docker compose up -d --force-recreate procmon-git-token cdm-api`. |
| A Run step cannot reach the database (Linux) | `DP_CLASS_HOST` and `DP_BIND` as in step 2. |
| Disk fills up | Class images and stopped run containers: `docker image ls` (repositories of your classes), `docker container prune` with care: only containers of this stack. |
