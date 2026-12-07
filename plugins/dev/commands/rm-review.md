---
description: "Roadmap — review a roadmap before it runs: its format, the order of its steps, the size and the request of each work, and on a black-box project its agreement with the map. What is wrong is corrected with the user; then the roadmap is marked reviewed and /dev:rm-exec can execute it. Use after /dev:rm-prepare, or when the user says review the roadmap, controlla la roadmap, skontroluj roadmapu."
---

## Prerequisites
- Read the Memory Bank (skip the subdirectories) if not already done this session.
- `j-settings.md` at the repository root (missing → run `/dev:j-setup` first).
- `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/roadmap.md` — the format a roadmap is checked against (§1).
- The roadmap: `{@tasks}/bbc/BBC-MAP.md`, `## Roadmap`, when the map exists — with
  `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/bbc.md`, the steps of the method; otherwise `{@tasks}/ROADMAP.md`
  (missing → `/dev:rm-prepare` first).

## Steps

### 1. Read it
The whole file. With a map, its index of the BBs and its dependency graph too.

### 2. Check it
Each finding names the roadmap's line it is about.
- **A. The format** — a line that is not in the format of `roadmap.md` §1: a work without its command, a
  command that is not in the table of §1, a step without its number.
- **B. The order** — no work needs what a later step builds; every `— after` names a step that exists;
  the steps have no cycle.
- **C. The works** — a work is one feature: a title with an "and" is two works; a `Request:` says what the work must do and how it is seen done,
  complete enough that its requirements need no question.
- **D. The map**, only with one — every black box to build is a work, the Core before them, the audit last;
  the integrations come after the BBs they compose, the flows after the integrations (`bbc.md`, the
  steps of the method).

### 3. Correct it with the user
Show the findings, the critical ones first. Each one is corrected in the roadmap on the user's word
(AskUserQuestion), or kept with the user's reason written beside the work. A corrected roadmap is
checked again from step 2.

### 4. Mark it
`Reviewed: YYYY-MM-DD` is written only when no finding is left, under `## Roadmap`. A roadmap changed
after that line loses it, and is reviewed again.

### 5. Commit and STOP
Only the roadmap's file:
```bash
git add <the roadmap's file>
git commit -m "docs(roadmap): reviewed YYYY-MM-DD"
```
```
Roadmap reviewed: <the roadmap's file>.
Next: `/dev:rm-exec`.
```

## Rules
- No code is written, and no plan.
- A finding names its line in the roadmap.
- The roadmap is the user's: it changes only on their word.
