---
description: "The roadmap — the works of a development in order, in one format for every project: where it lives, what a step and a work are, who marks a work done. Read by the rm-* commands and by the bbc-* commands that write or mark a roadmap."
---

# Roadmap

Read first, when it is not in your context in full: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/sys.md` — who you are.

A roadmap is the order of the works of a development, approved by the user before any of them starts.
Each work is taken from its request to the merge by the command its line names; the roadmap says which
works, in which order, and which of them are done.

---

## 1. The format

A project designed as black boxes keeps its roadmap in `{@tasks}/bbc/BBC-MAP.md`, under `## Roadmap`; any other project in `{@tasks}/ROADMAP.md`.

```markdown
## Roadmap
Reviewed: YYYY-MM-DD

### 1. <the step's title>
- [ ] <title> — `/<command> <argument>`
  Request: <what the work must do and how it is seen done>

### 2. <the step's title> — after 1
- [ ] <title> — `/<command> <argument>`
- [ ] <title> — `/<command> <argument>`
```

- A step is `### N. <title>`, with `— after N, M` when it needs other steps done first; the steps have
  no cycle.
- A work is one line: `- [ ] <title> — `/<command> <argument>`` — one branch, one plan, one merge.
- `Request:`, under a work's line, is what the work must do, in words complete enough to be that work's requirements;
  a work of a black box has none, its request is the map's.
- `- [x]` is a work done. A step is done when every work of it is.
- `Reviewed: YYYY-MM-DD`, under the heading, is written by the review that approved the roadmap:
  `/dev:rm-review`, or `/dev:bbc-review` for a map's.
- In `{@tasks}/ROADMAP.md` the `## Roadmap` follows `## Requirements`:
  what the whole development is for, as the BRAINSTORM of `/dev:rm-prepare` closed it.

The commands a work may name:

| Command | The work |
|---|---|
| `/dev:j-new-feature` | a feature, from its `Request:` |
| `/dev:bbc-core` | the Core of the contracts of the map |
| `/dev:bbc-plan` `BB<N>-<name>` | one black box |
| `/dev:bbc-integrate` `BB<N>-<name> BB<M>-<name>` | black boxes together |
| `/dev:bbc-e2e` | the flows of the map |
| `/dev:bbc-audit` | the code against the map: a report, and the user decides what is fixed |

The command of a work's line is written as it runs in this project — with its plugin's name where the
set is installed as a plugin — as this table writes it.

## 2. Who marks a work

`/dev:j-close` marks a work done when it closes it, and `/dev:bbc-audit` marks its own line when its report is
written. Nothing else changes a `- [ ]`: a work is done when it is merged, not when its plan is
executed.

A black-box work's line is found by the `Flow:` line of its `notes.md` (`bbc.md` §2) — the command's
name, without a plugin's. Any other work's line is found
by the line `Roadmap: <the work's title>` of its `notes.md`, which `/dev:rm-exec` writes when it starts the
work. A work started by hand, without `/dev:rm-exec`, is marked by hand.

A roadmap changes — a work added, removed or moved — only with the user, and is reviewed again.

## 3. The lead, the executor, the helpers

The lead is the session that runs `/dev:rm-exec`: it decides.
It runs the phases of each work, answers what those phases ask the user from the roadmap and the code,
writes each answer in the work's `notes.md` under `## Decided by the lead` with its reason, reads every
report, and is the only one that merges.

The executor is a subagent the lead starts with the model of `@executor-model` (`j-settings.md`;
`inherit`, or no key, is the lead's own), where the host lets the caller choose a subagent's model —
otherwise on the model the host gives its subagents. It executes one plan and writes its code.
One executor at a time in a working folder: the CVM keeps one execution there (`.cvm/`), and two would
overwrite each other. Its brief, given as it is with the plan's path filled:

```
Read `${CLAUDE_PLUGIN_ROOT}/commands/j-cvm-exec-plan.md` in full and execute the plan <path> as it says, from its
step 1 to «Execution completed»: one CVM call at a time, each task done before its answer.
Do nothing the tasks do not ask: no merge, no push, no change of the plan file.
Answer with one of: `completed` and the last commit; or `stopped`, with the page's step that says to
stop (4: no fix is found; 5: the plan is wrong), the block, the phase and what the evidence shows.
```

A helper reads and reports: it changes no file, and decides nothing.
It runs on the lead's model, beside the executor or after it, with one question: the change of a work
read against the mindsets, as `j-close.md` step 3 states it; or the code the next work touches, read
with `code-navigation.md`. A report says what it read and what it found, with the file and the line;
the lead checks a finding in the code before acting on it.
