---
description: Parse and execute a plan — TDDAB or Step — with the CVM planexecutor, block by block, in the phases the planexecutor runs. Resumes after an interruption. Use when the user says execute plan, esegui piano, run plan CVM.
---

# CVM Execute Plan

The planexecutor is a program that runs inside the CVM: it holds the plan, the state and the order
of the phases, and every task it hands out says what to do and what to answer. This command starts it
and drives it: it takes a task, does it, reports the outcome.

## Prerequisites

- The CVM MCP server answers (`mcp__cvm__parsePlan` is available). When it is not: run
  `/dev:j-mcp-setup`, choose CVM, come back. STOP.

## Steps

### 1. The plan
- The path the user gave; otherwise the plan path in the Memory Bank's `activeContext.md`; otherwise
  ask with AskUserQuestion and wait.
- **The plan file is not read as a whole here, and no plan file is searched for.** Each task points at
  the part of the plan its phase needs; reading the whole plan beside it invites working ahead of it.
- `mcp__cvm__parsePlan` with `filePath`, the path. Invalid → show the errors and STOP. Valid → its
  answer lists `blockIds`, the ids of the plan's blocks.
- **Then the progress that is there, before the planexecutor starts.** `.cvm/uplan-progress.json` is
  the list of the block ids the planexecutor completed, and it skips a block whose id is there,
  silently: that is how an interrupted plan resumes, and why the list of one plan must not be there
  when another one starts — every plan numbers its blocks from `01`. Whose list it is, is read from
  the ids: the plan's own are the `blockIds` of `parsePlan`'s answer.
  - no `.cvm/uplan-progress.json` → the plan starts;
  - every id of the list is a block id of this plan → the list is this plan's and is kept: the plan
    resumes after its last completed block;
  - the list has an id that is not a block of this plan → it is another plan's, finished or not: copy
    it to `.cvm/uplan-progress.<yymmddhhmm>.bak.json`, delete `.cvm/uplan-progress.json`, and say so
    in one line, with the name of the copy. No question is asked.
- To start the same plan over instead of resuming it, on the user's word only: delete
  `.cvm/uplan-progress.json`.

### 2. Start the planexecutor
```
mcp__cvm__loadFile → programId: "planexecutor", filePath: "@planexecutor"
mcp__cvm__start    → programId: "planexecutor", executionId: "run-<timestamp>"
```

### 3. The loop — one CVM call per turn
`mcp__cvm__getTask`, do the task, `mcp__cvm__submitTask` with the answer the task asks for, wait for
its reply, then the next `getTask` — until it answers "Execution completed". What each task does is
in the task and in the plan.
Every CVM call is made by the conversation that runs this command, one per turn: two in the same turn
put the phases out of step.

**The lines a task cites are read, always.** A task that points at lines of the plan file — `See
<plan> lines X-Y` — is done only after those lines are read, all of them: they hold the block's
reference code, its decisions and its Protocol D line, which the task's own text does not carry.
Nothing else of the plan is read.

**The FINAL REVIEW is not the final gate.** The planexecutor's last task asks for "a final full test
suite": what it runs is the mission's `## Commands` — each component's gate and `@test-fast` — once.
`@gate-final` — the slow tests, the end-to-end run, the builds, the audit — is not run here, nor
after a block, nor because a task's words seem to ask for it: it takes minutes, and it is
`/dev:j-close`'s, once, on the finished work. A plan written before this rule, whose `## Commands` names
`@gate-final`, is executed the same way.

### 4. When a fix cannot be found
The planexecutor repeats FIX and RE-VERIFY until the block passes; it has no limit. When the evidence
gives no fix, stop and tell the user: the plan may need to change.

### 5. The plan does not change during the execution
The planexecutor loads the plan when it starts and hands out every block from that copy. Editing the
plan file, or running `parsePlan` again, changes nothing it hands out: the execution and the file
stop agreeing. A FIX fixes the code. When the plan itself is wrong — a command that cannot run, a name
the gate refuses, a step that cannot be done as written — stop and tell the user what and why. The
plan is corrected and reviewed (`/dev:j-review-plan`), then this command runs again: `parsePlan`, start,
and the blocks already completed are skipped.
