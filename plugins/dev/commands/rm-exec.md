---
description: "Roadmap — execute a reviewed roadmap as its lead: for each work, the phases of the work's own command, the plan reviewed, its execution by a subagent on the project's executor model, the change read, the work closed on the base branch; then the next work. It stops only when it is blocked. Use when the user says execute the roadmap, esegui la roadmap, vai con la roadmap, spusti roadmapu, or sets it as a goal."
---

## Prerequisites
- Read the Memory Bank (skip the subdirectories) if not already done this session.
- `j-settings.md` at the repository root (missing → run `/dev:j-setup` first): `@merge-strategy`,
  `@executor-model`.
- Read in full: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/junior.md`, `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/development-workflow.md`
  and `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/roadmap.md` — the format (§1), who marks a work (§2), the lead, the
  executor and the helpers (§3).
- The roadmap, where `roadmap.md` §1 says it lives; with a map, `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/bbc.md` too.
- The CVM answers (`mcp__cvm__parsePlan` is available). When it is not: `/dev:j-mcp-setup`, CVM. STOP.

## Purpose
The session is the lead (`roadmap.md` §3). It runs the commands that already exist, in their order, and
repeats none of their steps here. The user approved the roadmap when it was reviewed, so the lead
decides inside each work and stops only as «When the lead stops» says.
To leave it unattended, the user may set the host's goal on it, when the host has one: «every work of
the roadmap is `- [x]`, or `/dev:rm-exec` reported a STOP».

## Steps

### 1. The roadmap
No `Reviewed:` line → STOP: `/dev:rm-review` first.
`git status --porcelain` not empty, or a work in progress in the Memory Bank that is not a work of this
roadmap → STOP, saying which.
**Update MB** in `activeContext.md`: `@roadmap::<the roadmap's file>`.

### 2. The next work
The next work is the first `- [ ]` of the first step whose `— after` steps are done.
None left → step 8. A work the Memory Bank shows in progress (`@feature`, `@state`) is resumed at its
phase, as `/dev:j-continue` reads it.

### 3. Its phases
The page of the work's command is read in full and followed step by step, from its first step to its
STOP. The lead writes the line `Roadmap: <the work's title>` in the work's `notes.md`, under its title,
as soon as the page creates the file (`roadmap.md` §2); a black-box work has its `Flow:` line and gets
none.
Where that page asks the user, the lead answers: the name from the work's title; the requirements from
its `Request:`, or from the map; the approval of the inventory and of the organization by deciding
them against the mindsets and the code. Every answer is written in the work's `notes.md`,
under `## Decided by the lead`, each with its reason. What the lead cannot decide is a stop (below).
The BRAINSTORM is skipped (`development-workflow.md` `## BRAINSTORM — reasoning with the user`): the work's `Request:` is its agreed summary.
The plan is reviewed with `/dev:j-review-plan` until it is approved, as the command's page already says.

### 4. The execution
The lead starts the executor (`roadmap.md` §3) with the plan's path, and waits for its answer.
The lead calls no tool of the CVM while an executor runs.
While it waits it may start one helper (`roadmap.md` §3) on the code the next work touches, and keeps
its report for that work's ANALYZE.
- `completed` → step 5.
- `stopped` because the plan is wrong (the page's step 5) → the lead corrects the plan,
  has it reviewed with `/dev:j-review-plan`, and starts the executor again: the blocks already completed
  are skipped.
- `stopped` because no fix is found (the page's step 4) → the executor is started once more,
  with what it reported. Stopped again on the same block → STOP.

### 5. The change, read
One helper reads the work's change against the mindsets, as `j-close.md` step 3 states it; the lead
checks each finding in the code. A violation is fixed before the close: a block added to the work's
plan, reviewed, executed as step 4.

### 6. The close
`/dev:j-close`, as it is written, without its step 8: the lead deploys nothing.
Its final gate, its merge as `@merge-strategy` says, its rotation of the Memory Bank, the work's line
marked (`roadmap.md` §2).
With `pr` or `gitflow` the work ends at its pull request → STOP: the next work starts from a base that
has this one; `/dev:rm-exec` again once it is merged.

### 7. Again
One line to the user: the work, its merge commit, what the lead decided. Then step 2.

### 8. The roadmap is done
**Update MB:** `@roadmap` cleared. The report: each work with its commit, every `## Decided by the lead`
by its file, and what was not deployed (`/dev:j-deploy`, `/dev:j-release`).

## When the lead stops
Each stop says the work, the phase and what is needed, and leaves `@roadmap` in the Memory Bank, so that
`/dev:rm-exec` resumes there.
- The work's command stops by its own rule: a contract, a boundary or a decision of the map must change
  (`/dev:bbc-refactor`, the user's); a class to close (`code-principles.md` 1.9); a `Request:` that does not
  say enough to write the tests.
- The roadmap itself must change: a work missing, one that cannot be done before another.
- the executor stopped twice on the same block with no fix found (step 4).
- `/dev:j-close` finds the work not complete (its step 1 asks); the final gate is red and its cause is not in this work;
  a merge conflict (its step 7 asks).
- `/dev:bbc-audit` → its report is written, then STOP: what is fixed is the user's to decide.

## Rules
- One work at a time, and one executor at a time.
- The lead writes no code outside a plan; a helper changes no file.
- Nothing is deployed, and no branch is deleted.
- Every decision of the lead is written where the user finds it.
