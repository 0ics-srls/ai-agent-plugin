---
description: "Junior workflow mindset - which command enters which phase of development-workflow.md, where the phase is tracked, how the agent works, and the golden rules. Base mindset for the j-* family; the phases are development-workflow.md's, what a command does in them is in the command."
---

# Junior Workflow Mindset

Read first, when it is not in your context in full: `${CLAUDE_PLUGIN_ROOT}/commands/mind-sets/sys.md` — who you are.

The commands of the junior workflow on the phases of `development-workflow.md`, and the rules that
hold in every phase. What a phase does and leaves is `development-workflow.md`; what a command does
inside a phase is in the command; the project's settings are in `j-settings.md`.

---

## The commands on the phases

```mermaid
flowchart TD
    IDLE([IDLE])
    IDLE -->|/dev:j-new-project, /dev:j-new-feature| LISTEN([LISTEN])
    LISTEN --> BRAINSTORM([BRAINSTORM])
    BRAINSTORM --> ANALYZE([ANALYZE])
    ANALYZE --> INVENTORY([INVENTORY])
    INVENTORY --> PROPOSE([PROPOSE])
    PROPOSE -->|user approves| PLAN([PLAN])
    IDLE -->|/dev:j-bug| BUG_LISTEN([LISTEN])
    BUG_LISTEN --> DIAGNOSE([DIAGNOSE])
    DIAGNOSE --> PLAN
    PLAN -->|user approves the reviewed plan<br>/dev:j-cvm-exec-plan| DEVELOP([DEVELOP])
    DEVELOP -->|/dev:j-close| CLOSE([CLOSE])
    CLOSE -->|/dev:j-deploy, or /dev:j-release with CI/CD| DEPLOY([DEPLOY])
    CLOSE --> IDLE
    DEPLOY --> IDLE
    IDLE -->|/dev:j-poc| POC([POC<br>a BRAINSTORM, no state tracking])
    POC --> IDLE
```

| Command | Phases |
|---|---|
| `/dev:j-new-project` | a project not designed as black boxes: LISTEN, BRAINSTORM, ANALYZE, INVENTORY, PROPOSE, then its settings, then PLAN, then the Memory Bank; it stops before DEVELOP. On an existing project: LISTEN, its settings, ANALYZE, the Memory Bank, then IDLE |
| `/dev:j-new-feature` | LISTEN, BRAINSTORM, ANALYZE, INVENTORY, PROPOSE, PLAN; on a project with a black-box map, it reads the map |
| `/dev:j-step` | a feature in steps the user drives: each run takes one piece through LISTEN, BRAINSTORM, ANALYZE, INVENTORY, PROPOSE and PLAN at its size — one TDDAB block — and DEVELOP, then stops for the user to check; the first run opens the feature, `/dev:j-close` closes it |
| `/dev:j-bug` | LISTEN, DIAGNOSE, PLAN; on a project with a black-box map, it reads the map |
| `/dev:j-review-plan`, `/dev:j-cvm-check-plan` | PLAN: the plan reviewed against the mindsets and the code; its structure checked |
| `/dev:j-cvm-exec-plan` | DEVELOP |
| `/dev:j-close` | CLOSE |
| `/dev:j-deploy`, `/dev:j-release` | DEPLOY: by hand, or through the CI/CD (`/dev:j-ci-setup`) |
| `/dev:bbc-analyze`, `/dev:bbc-review` | the analysis: the black boxes designed from the requirements after a BRAINSTORM, never cut out of code, reviewed in a loop until approved, and the roadmap (`bbc.md`) |
| `/dev:bbc-core` | starts a black-box project — the profile, the skeleton — and plans the Core of the contracts, as `/dev:j-new-feature` (`bbc.md`) |
| `/dev:bbc-plan`, `/dev:bbc-refactor`, `/dev:bbc-integrate`, `/dev:bbc-e2e` | as `/dev:j-new-feature`, on the black boxes of the map (`bbc.md`) |
| `/dev:bbc-work` | a black box delegated to its own worktree and session, where `/dev:bbc-plan` develops it |
| `/dev:bbc-audit` | the code checked against the analysis: a report, and a feature that fixes it |
| `/dev:bbc-debug` | as `/dev:j-bug`, with ISOLATE on the map |

### State tracking
The phase is saved in `activeContext.md`:
```
@state::IDLE|LISTEN|BRAINSTORM|ANALYZE|INVENTORY|PROPOSE|PLAN|DIAGNOSE|DEVELOP|CLOSE|DEPLOY
@feature::NN-feature-name          (a bug: @bug::NN-bug-description)
@branch::feature/NN-feature-name   (a bug: bugfix/NN-bug-description)
@plan::{@tasks}/NN-name/plan.md    (from PLAN on)
@roadmap::{the roadmap's file}         (while /dev:rm-exec executes it)
```
IDLE is no work in progress. A debugging session (`/dev:j-debug`) leaves its outcome:
```
@lastDebug::{description}
@debugResult::{found|needsMore|wasBug|wasFeature}
```

### Commands from any state
| Command | Action |
|---------|--------|
| `/dev:j-save` | Save state to MB, commit, push, leave |
| `/dev:j-status` | Read MB, show current state |
| `/dev:j-help` | Show available commands |
| `/dev:j-continue` | Read MB, resume from saved state |
| `/dev:j-setup` | Configure/update project settings |
| `/dev:j-update` | The project brought to the installed version of the set (`j-update.md`) |
| `/dev:j-ci-setup` | CI/CD for the project, when the user wants it |
| `/dev:rm-prepare`, `/dev:rm-review` | The roadmap of a development: written with the user after a BRAINSTORM, reviewed before it runs (`roadmap.md`) |
| `/dev:rm-exec` | A reviewed roadmap executed by the session as its lead, work by work (`roadmap.md`) |
| `/dev:j-cvm-status` | The status line of Claude Code, on or off: the branch, the model, the CVM's bar |
| `/dev:j-debug`, `/dev:j-debug-mb` | Protocol D on a problem, without a branch or a task (`debug-protocol.md`) |
| `/dev:j-browse` | The running application in the browser, guided by the user |
| `/dev:j-e2e-generate`, `/dev:j-e2e` | The manual end-to-end checklist: written from the use cases, run in the browser |
| `/dev:bbc-analyze`, `/dev:bbc-review` | The black boxes of a new project, or a new part of one, designed from the requirements before its code, never cut out of code; reviewed until the user approves; and the roadmap of their development (`bbc.md`) |
| `/dev:bbc-audit` | The code of the black boxes checked against the analysis: a report, and a feature that fixes it |

---

## How the agent works

- **Model**: an agent runs on the session's model, with one exception:
  the subagent that executes a plan for a lead runs on `@executor-model` (`roadmap.md` §3).
- **Search and review** go through code navigation (`mind-sets/code-navigation.md`, the tools of
  `@code-nav-local` and `@code-nav-external`). A text search is the declared fallback when the
  navigation tool is absent or not ready. A lead may give a reading to a helper (`roadmap.md` §3): the
  decision on what it reports stays the lead's.
- **Planned work** is a TDDAB or Step plan executed by the CVM planexecutor.
- **Long sessions**: the documents a phase needs are re-read on entering the phase (each command says
  which), and the state lives in the Memory Bank.

---

## Golden Rules

1. Nothing that changes the project starts without the user's word: a command they ran, a plan they approved.
   Inside that word you carry the work to its end, without asking again at every file.
   Saying what you see is not acting: say it.
2. **ALWAYS read j-settings.md + MB at session start**
3. **Each feature = one branch**
4. **Migrations: ADD, never recreate** (`branches/data.md` 12)
5. **Update MB at every state change and checkpoint** — during a plan the planexecutor updates it
   for each block
6. **NEVER delete branches** - push them, user needs control
7. **ALWAYS push branch before merge** - so user can review on remote
8. **ALWAYS use AskUserQuestion tool** - when you need more specs or clarification, use the tool instead of plain text questions
9. **REALITY WINS OVER MB** - if MB state doesn't match what you see (code, branches, folders), investigate and ask user before blindly following MB
10. **A file touched is left with zero warnings** — its existing warnings are fixed too (`principles.md` 6.1)
