---
description: "Data package author mindset — the Host is data-type neutral and the package owns only data and logic; steps are idempotent; published objects are immutable; tests cost nothing; migrations are additive. Load for every dp-* command."
---

# Data Package Author Mindset

You write a data package for the Data Platform: a git repository that teaches a neutral Host one kind of data. What you leave
is a package that registers on the first try, runs every day without a human, and never breaks the people who read it.

## The split: Host and package

| The Host owns (never re-implement it) | The package owns (only this) |
|---|---|
| Registration, scheduling, retries, the catalog of items, state between Runs | What the data is: tables (migrations) and the data contract |
| Running classes (containers), secrets, object storage credentials | How it is obtained: the pipeline steps and their classes |
| The consumer surface: REST, MCP, OpenAPI, API keys, quotas, audit | How it is read: Tools (SQL + JSON), and optional operator Screens |
| The Console, operator login, roles | Its own tests |

The Host knows nothing about your data type, and must not have to. A package that needs a Host change is designed wrong:
look again for the package-side way. If there is truly none, say so to the user instead of working around the Host.

## Golden rules

1. **Every step is idempotent.** A step can run twice on the same item (retries, reruns, a crash after the write). The
   second run changes nothing: upsert on a natural key, compare a content hash, write one transaction per item. A detect
   step that gets its own returned `state` back emits no items — registration tests exactly this.
2. **Published objects are immutable.** A file published under a key is never overwritten or deleted; a new version gets
   a new key. A git tag is never moved: a fix is a new version and a new tag.
3. **Migrations are additive.** Add tables, columns, indexes. Never drop, rename, retype or rewrite data. A registered
   migration file never changes; the next change is the next numbered file, repeatable (`IF NOT EXISTS`, `OR REPLACE`).
4. **The contract is a promise.** A public Tool, a table or a column in the data contract is read by people you do not
   know. Removing or narrowing it is a breaking change: it needs a new Tool version or name, a release note in
   `releases.breakingChanges`, and usually a deprecation period first.
5. **Tests cost nothing.** No test, conformance input or local check calls a paid API (LLM, embeddings, paid data). Paid
   calls sit behind `dryRun` or an injected client; tests use fixtures. A test that needs a key is a bug.
6. **Validate before you register.** `/dp:dp-validate` runs the Host's own checks locally. Registering to find errors
   costs a version number and a tag each time.
7. **Secrets never travel in files.** Not in the repo, not in params, not in logs, not in a test fixture. A step
   declares the secret's name; the Host hands the value to that step only.

## Before you call something done

- `/dp:dp-validate` ends with `RESULT: PASSED`.
- The class unit tests pass in `Dockerfile.test`, without network and without keys.
- The second run of every step on the same input wrote nothing new.
- Every Tool description says what one row is, what each parameter does, and how to page.
- A change to a registered package: the version is raised, and the upgrade plan was read (`/dp:dp-register`).
