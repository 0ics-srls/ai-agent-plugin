---
description: "Bring the project to the installed version of the set: every update entry newer than the project's @set-version, in version order, each repair on the user's word; then the version recorded and committed. /dev:j-setup runs the same steps by itself. Use when the status line says the project is behind the set, after updating the set, or when the user says update, aggiorna il set, aggiornamenti, /dev:j-update."
---

# /dev:j-update — the project brought to the installed version of the set

A fix of the set reaches a project already set up through this command. The project records the
version of the set it was brought to, `@set-version` in `j-settings.md`; a release that asks something
of an existing project has an update entry, `${CLAUDE_PLUGIN_ROOT}/support/update/entries/<version>.md`, with its
`## Check` and its `## Repair`. An entry checks the STATE of the project, not what changed: it can run
again on a project already right, or on one that never recorded a version, and finds nothing.
`/dev:j-setup` runs steps 1, 3 and 4 of this command by itself (its step 19): a project just set up is at the
installed version. The status line says when a project is behind, after the set was updated.

## Prerequisites
- Read the Memory Bank (skip the subdirectories) if not already done this session.
- `j-settings.md` at the repository root (missing → run `/dev:j-setup` first: a project not set up has
  nothing to update).

## Steps

### 1. The versions
Run, from the project's root:
`python3 ${CLAUDE_PLUGIN_ROOT}/support/update/version.py`
(`python` where `python3` does not answer).
- Exit 0 → the project is at the installed version: one line, STOP.
- Exit 2 → the installed version cannot be read: its line, STOP.
  (A copy of the set inside the project, not a submodule nor the plugin, has no version of its own.)
- Exit 1 → its lines: the installed version (`installed`), the project's (`project`, `none` when it was
  never recorded), the entries to run (`entry <path>`, in version order, none or more).

### 2. A clean tree
`git status --porcelain` not empty → STOP: the update is committed alone. Say what is pending, and that
`/dev:j-save`, a commit or a stash comes first.

### 3. The entries
Each entry of step 1, in its order, read in full:
- its `## Check` run, and what it found shown;
- nothing found → one line, and the next entry;
- otherwise its `## Repair` shown, and each repair is made only on the user's word (AskUserQuestion:
  repair now, or stop here). The repair is made as the entry writes it, then its `## Check` again.
A repair the user refuses stops the run: `@set-version` stays at the version before that entry
— the version of the last entry done, or the project's own when none was — and the next `/dev:j-update`
asks again.

### 4. The version
`@set-version: <the last version whose entries are all done>` written in `j-settings.md`, under
`## Project` — the installed version when every entry was done.

### 5. Commit
```bash
git add j-settings.md <each file a repair changed>
git commit -m "chore(set-update): <the project's version, or none> → <the version written>"
```
Every commit of this command begins with `chore(set-update):`.

### 6. Report
Each entry: found nothing, repaired, or refused; the version written; what is left to the user — a
secret that no longer decrypts is committed again from its plaintext, by them.

## Rules
- Nothing is repaired without the user's word.
- An entry is never skipped: the entries run in version order, all of them.
- The version never goes past an entry not done.
- No file is changed but those an entry names and `j-settings.md`.
