---
description: "Check a data package locally with the Host's own registration checks (manifest, static checks, classes, conformance, migrations, contract test, Tools, package tests, compile) before registering it. Use when the user says validate, check the package, will it register, or before every tag."
---

## Prerequisites
- If not read this session: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md`
- Docker and bash. The `dataplatform-api` image of the Host version you target (see `/dp:dp-dev-stack`, step 1).
  The stack itself does not have to run.

## How it works (and why it stays in sync)
`${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh` builds a small runner ON TOP of the `dataplatform-api` image and calls
the Host's own registration stages from that image's code. The checks and messages are the Host's, of exactly that
version: a new Host image gives new checks with no plugin change. For the stages that need a database it starts a
throw-away Postgres set up like the Host's (removed at the end). Classes are built with `docker build`; their
`Dockerfile.test` runs first, as at registration.

Not covered locally (only at a real registration):
- the git checkout of a tag, and `allowedOrgs` with your real repo (it assumes `https://github.com/<DP_ALLOWED_ORG>/dp-<name>`);
- the rules of an UPGRADE against the version already registered (Tool versions, contract compatibility, migration
  history, release notes): read the upgrade plan with `/dp:dp-register`;
- the contract test runs the same `datacontract-cli` version as the Host's contract-test class, but not that class;
- the pagination rules of `keyset:` and `changefeed:` Tools (checked by the Gateway when it loads the catalog: a Tool
  that breaks them is left out of the catalog, the registration still succeeds). Check them by eye:
  `references/serving-tools.md`, "Pagination".

## Steps

### 1. Run it
```bash
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh" <package-dir>            # all stages, 1-5 minutes
bash "${CLAUDE_PLUGIN_ROOT}/support/dp/validate/dp-validate.sh" <package-dir> --quick    # manifest, static checks, compile: seconds
```
Settings come from the environment or from `~/.dp-dev-stack/.env`: `DP_IMAGE_REGISTRY`, `DP_VERSION` (which Host image),
`DP_ALLOWED_ORG` (your GitHub org; default `your-org`), `DP_GIT_TOKEN` (only for classes in other private repos).
The first run builds the runner image (a few minutes); later runs reuse it. It assumes the repo is named like the
folder; set `DP_REPO_NAME=dp-<name>` when the folder is named otherwise.

It leaves images behind: the runner `dp-validate:*`, `dp-validate-contract:*`, and one per class
`dp-validate/<repo>-classes-<step>-000000000000:local` (and `:local-test`). Remove them when done:
`docker image ls "dp-validate/*" -q | xargs -r docker rmi`.

### 2. Read the result
One line per stage: `PASS`, `FAIL` with EVERY issue of that stage (`Code: message [where]`), or `SKIP`.
It stops at the first failed stage, like a registration. The last line is `RESULT: PASSED` or `RESULT: FAILED`.

### 3. Fix and repeat
For each issue: find its code in `${CLAUDE_PLUGIN_ROOT}/support/dp/references/troubleshooting.md`, fix the cause, run again.
Use `--quick` while editing the manifest, Tools or UI; the full run before a commit you will tag.

Fix the package, never the check. If a check looks wrong for a good reason, tell the user: it is a Host question.

## Typical failures of the run itself
| Output | Fix |
|---|---|
| `Image ... not found` | The Host image is missing: `/dp:dp-dev-stack` step 1, or set `DP_IMAGE_REGISTRY` / `DP_VERSION`. |
| `No dataplatform.json in ...` | Give the package root folder (the one with `dataplatform.json`). |
| A class build fails | Run `docker build classes/<step>` yourself to see the full log. |
| `Dockerfile.test` fails | Your class unit tests fail: the log above the FAIL line shows them. |
