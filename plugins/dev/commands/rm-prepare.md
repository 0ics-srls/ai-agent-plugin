---
description: "Roadmap — write the roadmap of a development with the user: the works in order, each one feature with its request, in the format every project uses ({@tasks}/ROADMAP.md). It writes no plan and no code; /dev:rm-review reviews it, /dev:rm-exec executes it. Use when the user says roadmap, prepara la roadmap, piano dei lavori, priprav roadmapu, or has several features to build in order."
---

## Prerequisites
- Read the Memory Bank (skip the subdirectories) if not already done this session.
- `j-settings.md` at the repository root (missing → run `/dev:j-setup` first).
- `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/roadmap.md` — the format of a roadmap (§1) and who marks a work (§2).
- `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/code-navigation.md`, followed for every lookup of step 3.
- `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/development-workflow.md`, followed in step 2b.

## Steps

### 1. Where
`{@tasks}/bbc/BBC-MAP.md` exists → STOP: a map's roadmap is `/dev:bbc-review`'s (its step 5).
`{@tasks}/ROADMAP.md` exists → its works done stay as they are; the rest is prepared again with the
user, from step 2.

### 2. LISTEN
The user says what the development is for and the works they see in it. Write it under
`## Requirements` of `{@tasks}/ROADMAP.md`, as they speak. No code is read and nothing is proposed until
the user says "done".

### 2b. BRAINSTORM
When the user says "done": `development-workflow.md` `## BRAINSTORM — reasoning with the user`, with the list of a roadmap.
It rewrites `## Requirements` of `{@tasks}/ROADMAP.md` as one list, confirmed by the user; step 3 cuts
the works from it.

### 3. The works
The code the development touches is read with `code-navigation.md`, only to cut the works and to order
them:
- A work is one feature: one branch, one plan, one merge.
- A work whose title needs an "and" is two works.
- A work that needs what another builds comes in a later step, `— after N`; works with no such need
  share a step.
- Each work gets its `Request:` — what it must do and how it is seen done — and the command
  `/dev:j-new-feature`.

### 4. The user approves
Show the roadmap as it will be written, and ask with AskUserQuestion: approved, or what to change.
The roadmap is written only when the user approves it: then `{@tasks}/ROADMAP.md`, in the format of
`roadmap.md` §1, without the `Reviewed:` line — the review writes it.

### 5. Commit
On the base branch of `@merge-strategy`, or the branch the user is on; only this file:
```bash
git add {@tasks}/ROADMAP.md
git commit -m "docs(roadmap): the works of <title>"
```

### 6. STOP
```
Roadmap written: {@tasks}/ROADMAP.md — <N> works in <M> steps.
Next: `/dev:rm-review`, then `/dev:rm-exec`.
```

## Rules
- It writes no plan and no code: each work's plan is written when `/dev:rm-exec` reaches it.
- The roadmap is the user's: a work is added, removed or moved only on their word.
- Whatever is not decided is asked with AskUserQuestion.
