# dp — a plugin of the ai-agent catalogue

**v2.32.3** — Data packages for the Data Platform (dp-*): scaffold, change, validate locally with the Host's own checks, register; with a local Data Platform in docker.

Start with `/dp:dp-help`. A data package is a git repo that teaches the data-type-neutral Data Platform Host one kind
of data: its tables, how it is fetched, and the Tools that serve it on REST and MCP.

| Command | What |
|---|---|
| `/dp:dp-help` | The idea, the words, which command when |
| `/dp:dp-dev-stack` | A local Data Platform in docker (Console, Gateway, class runner, Postgres, Keycloak, MinIO) |
| `/dp:dp-new-package` | A new package from a template that already passes registration, adapted to your data |
| `/dp:dp-change` | Add or change a step, a Tool, a migration, the contract, a secret, a Screen |
| `/dp:dp-validate` | The Host's own registration stages, run locally on a folder |
| `/dp:dp-register` | Register, or upgrade through the upgrade plan; read the results |

Pages loaded when needed: `references/` (manifest, pipeline, proc-protocol, database and migrations, serving Tools,
dataset contract, package UI, secrets and storage, versioning, testing, troubleshooting). Mindset:
`commands/mind-sets/dp.md`.

Needs docker and bash (Git Bash on Windows), and the Data Platform images: no public release of them exists yet
(see `dev-stack/README.md`).

Install: `claude plugin marketplace add 0ics-srls/ai-agent-plugin`, then `claude plugin install dp@ai-agent`. How to
update and the other plugins of the catalogue are in the repository's README: https://github.com/0ics-srls/ai-agent-plugin

Copyright (c) 2026 0ics srl. Mozilla Public License 2.0, see LICENSE.
