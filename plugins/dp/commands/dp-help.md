---
description: "Data Platform — what it is, how a data package splits from the Host, the words, and which dp-* command to use for what. Use first, or when the user asks what the Data Platform or a data package is."
---

## Show
```
=== DATA PLATFORM: AUTHORING A DATA PACKAGE ===

THE IDEA
  The Data Platform Host is neutral: it knows no data type. A DATA PACKAGE (a git repo) teaches it one:
  what the tables are, how the data is fetched, and how it is read. Register the package, and the Host
  runs its pipeline on schedule and serves its Tools on REST, MCP and OpenAPI.

  HOST (not yours)                         PACKAGE (yours)
  registry, scheduler, retries, catalog    dataplatform.json      the manifest
  class runner (containers), secrets       classes/<step>/        pipeline classes (Dockerfile + manifest.json)
  Gateway: REST /v1, MCP /mcp, API keys    schema/migrations/     tables, additive SQL
  Console, operator login                  serving/dataset.odcs.yaml   the data contract
                                           serving/tools/{public,operator}/  Tools = JSON + SQL
                                           tests/                 SQL, Tool and conformance tests
                                           ui/dist/               optional operator Screens

THE LIFE OF A PACKAGE
  /dp:dp-dev-stack     start a local Data Platform (docker) — once per machine
  /dp:dp-new-package   scaffold a package from the template, adapted to your data
  /dp:dp-change        add or change a step, a Tool, a migration, the contract or a Screen
  /dp:dp-validate      run the Host's own registration checks locally — before every commit you tag
  /dp:dp-register      register or upgrade it (local stack or a real platform), read the plan and the results

WORDS
  Host        the platform itself (Console + API, Gateway, class runner)
  Package     the git repo with dataplatform.json; name <name>, repo dp-<name>, dataset schema ds_<name>
  Source      one configured origin of data, created by an operator from a Source type of the package
  Run         one pass of the pipeline for one Source
  Step        one entry of the pipeline; it runs a class
  Class       a container image built from a folder with Dockerfile + manifest.json, speaking proc-protocol on stdin/stdout
  Item        one unit of work found by the detect step (e.g. a file version); kept in the catalog per Source
  Catalog     the items a Source has seen; the Host skips items it already processed
  Tool        a named, parameterised SQL query: public (consumers) or operator (Console)
  Contract    serving/dataset.odcs.yaml (ODCS): the tables and columns you promise to readers
  Ready       the status of a package version that registered and serves

REFERENCES (read the one you need, when you need it)
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/manifest.md            dataplatform.json, every field
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/pipeline.md            sources, detect, catalog, items, runs, class pinning, workspace
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/proc-protocol.md       what a class is and how it talks
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/database-migrations.md schema, roles, what a migration may contain
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/serving-tools.md       Tools, pagination, limits, public vs operator
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/dataset-contract.md    the ODCS data contract
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/package-ui.md          operator Screens
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/secrets-storage.md     Host secrets, Source secrets, object storage
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/versioning.md          versions, upgrades, breaking changes, release notes
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/testing.md             the tests a package has, no paid calls
  ${CLAUDE_PLUGIN_ROOT}/support/dp/references/troubleshooting.md     every registration error: cause and fix

MINDSET
  ${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/dp.md — idempotent steps, immutable objects, additive migrations, free tests.
```
