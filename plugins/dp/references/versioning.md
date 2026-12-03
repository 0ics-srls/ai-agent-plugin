# Versioning and upgrades

Read this when you release a new version of a data package, change a Tool, the data contract or a migration of a registered package, or when an upgrade plan is refused.
Examples use package `example` (repo `dp-example`).

## The versions you manage

| Version | Where | Rule |
|---|---|---|
| Package version | `version` in `dataplatform.json` | SemVer `MAJOR.MINOR.PATCH[-pre][+build]`. Each registration needs a version higher than the one serving now. |
| Git tag | your repo, e.g. `v1.2.0` | Register the package at this tag. Tag = `v` + package version. Never move or delete a pushed tag. |
| Tool version | `version` in each Tool JSON | Integer >= 1. Never lower than the registered one. Raise it when that Tool's parameters, output or behaviour change. |
| Contract version | `version` in `dataset.odcs.yaml` | SemVer. Raise it when tables or columns change. Independent of the package version. |
| Class pins | `class` in `pipeline[]`, `...@<tag>` | A class is pinned to a tag and resolved to a commit. A class fix = a new class tag + a new package version. |

## How the Host treats a version

| Situation | Result |
|---|---|
| No version of the package is registered | Fresh registration. |
| Higher than the version serving now | Upgrade (plan first, then confirm). |
| Equal to the version serving now | Refused: `VersionAlreadyRegistered`. |
| Lower than the version serving now | Refused: `DowngradeNotSupported`. There are no downgrades. |
| A registration of this package is running | Refused: `RegistrationInProgress`. |
| An earlier attempt of the same version failed | Allowed again (failed attempts do not count). Still prefer a new patch version: the tag may already be in use. |

Only one version serves at a time. Runs already started finish on their old version.

## Choose the next number

| Change | Bump |
|---|---|
| A breaking change you must declare (see below), or anything that makes clients change code | MAJOR (MINOR while you are at `0.x`) |
| New Tool, new optional parameter, new table or column, new Screen, new Source type | MINOR |
| Bug fix with the same Tools and data shape | PATCH |
| Failed registration fixed | PATCH (new tag) |

This is a convention; the Host only requires "higher".

## Upgrade flow

1. Commit, build `ui/dist` if the UI changed, push, tag `v<version>`, push the tag.
2. Plan: an Operator requests an upgrade plan for the tag. The Host runs `Checkout`, `Manifest`, `StaticChecks` and the upgrade rules. Nothing changes yet. The plan expires after 1 hour.
3. Review: the plan lists breaking changes, release notes, new migrations, added and removed Tools, and every rule verdict (`Ok`, `Warn`, `Block`).
4. Confirm: the Host registers the planned commit (all stages, tests in a scratch schema), then switches: new version `Ready`, old version `Superseded`.

An `operator` may plan; confirming a version with a `ui` section needs `admin`.

## Upgrade rules

| Rule | Blocks when | Fix |
|---|---|---|
| Breaking Tool change declared | A public Tool was removed, got a new required parameter, or lost an enum value, AND `releases.breakingChanges["<new version>"]` is missing | Add the note (the plan then shows `Warn`), or avoid the break. |
| No removed table or column | A table or column of the old contract is gone from the new contract | Keep it. There is no override. |
| No column type change | A column's `physicalType` changed in the contract | Keep the type; add a new column. |
| Journalled migrations unchanged | An applied migration file was edited or deleted | Restore it byte for byte; add a new file. |
| New migrations idempotent | A new file is not additive, numbered below an applied file, or not repeatable | See `database-migrations.md`. |
| Source config still valid | A stored Source config fails the new `configSchema` of its Source type | Only add optional fields, or keep old values valid. |
| Source type not removed | A Source type that still has Sources is gone | Keep it. |

Registration stages also refuse, on every registration:

| Code | Cause |
|---|---|
| `ToolRemoved` | A Tool (public or operator) of the registered version is gone and was not `deprecated: true` there. |
| `ToolVersionRegression` | A Tool `version` is lower than the registered one. |

## Breaking changes by area

| Area | Breaking | Not breaking |
|---|---|---|
| Public Tools (detected) | Remove a Tool; add a required parameter; remove an enum value | Add a Tool; add an optional parameter; add an enum value; add an output column |
| Public Tools (not detected, still breaking for clients) | Remove or rename an output column; change a parameter or column type; tighten `minimum`/`maxLength`/`pattern`; change meaning or order; change pagination kind or key | Raise `maxRows`; improve the description |
| Operator Tools | Only your own UI depends on them; change them together with the UI in one version | — |
| Data contract | Remove a table or column; change `physicalType` (all blocked) | Add a table or column |
| Migrations | Edit, delete or renumber an applied file (blocked) | A new, higher, additive, repeatable file |
| Manifest | Remove a Source type with Sources; make an existing config invalid (blocked) | Add a Source type; add an optional config field |

## Remove or replace a public Tool

1. Version N: add the new Tool `<name>_v2`. Set `"deprecated": true` on the old Tool and raise its `version`. Clients now see a `Deprecation` header, a successor link to `<name>_v2`, and `[DEPRECATED]` in the MCP description.
2. Wait. A deprecated Tool keeps working for the deprecation window (Host default 90 days after version N was registered), then answers 410.
3. Version N+1: delete the old `.json` and `.sql`, and declare it in `releases.breakingChanges["N+1"]`.

## Release notes (`releases.breakingChanges`)

They live in `dataplatform.json`. Key = a package version; value = the note for that version.

```json
"releases": {
  "breakingChanges": {
    "1.0.0": { "message": "First release: items table and the items_page and feed_items Tools." },
    "2.0.0": {
      "message": "items_page now requires the parameter 'scope'. Callers must send scope=all to keep the old result.",
      "upgradeDeadline": "2027-03-31",
      "scopedImpact": "Public Tool items_page"
    }
  }
}
```

| Field | Required | Rule |
|---|---|---|
| key | — | SemVer of the version the note belongs to. |
| `message` | yes | Non-empty. What changed and what callers or Operators must do. |
| `upgradeDeadline` | no | `YYYY-MM-DD`. |
| `scopedImpact` | no | Who is affected (which Tools, Sources, Screens). |

- Required when the new version has a detected breaking Tool change: the key must be EXACTLY the new version, else the plan blocks with `UndeclaredBreakingChange`.
- The plan shows the notes of every version after the installed one up to the new one, in version order. An Operator jumping several versions reads all of them.
- Keep old entries. Never edit a released note; add a new version.
- Writing a note for every release (also additive ones) is good practice; it is the only changelog the Operator sees.

## Release checklist

- [ ] `version` raised in `dataplatform.json`; tag `v<version>` matches.
- [ ] Changed Tools have a higher `version`; no Tool lowered; removed Tools were deprecated in a registered version.
- [ ] Breaking public Tool change → `releases.breakingChanges["<new version>"]` with a clear `message`.
- [ ] Contract: nothing removed or retyped; contract `version` raised if tables or columns changed.
- [ ] Migrations: applied files untouched; new files numbered higher, additive, repeatable.
- [ ] Source types and configs still valid for existing Sources.
- [ ] `ui/dist` rebuilt and committed if `ui/src` changed.
- [ ] Tests pass locally (`testing.md`).
