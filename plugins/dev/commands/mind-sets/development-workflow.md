---
description: "Development workflow — the phases a piece of work goes through, from the request to the deploy, in any project and any language: what each phase does and what it leaves. The one place the process is written; junior.md maps the commands onto it."
---

# Development Workflow

The phases of a piece of work, in order, in any project and any language. Every command goes through
them — `junior.md` says which command enters which phase — and adds only what is its own. `notes.md`
is the task's file, in `{@tasks}/NN-<name>/`.

---

## The phases

| Phase | What it does | What it leaves |
|---|---|---|
| LISTEN | the user says what is needed; no code is read and nothing is proposed | `notes.md` `## Requirements` |
| BRAINSTORM | what LISTEN gathered is reasoned on with the user, until what will be built is what they need (`## BRAINSTORM — reasoning with the user`) | `## Requirements`, rewritten as one list and confirmed by the user |
| ANALYZE | the code the work touches and the mindsets that apply are read and understood; nothing is decided yet | `## Analysis` |
| INVENTORY | what already does each part of the job is searched, in the order of `principles.md` 2.3, by what it does and not by its name (`code-navigation.md`) | `## Inventory — capabilities and where they already live`: one line per capability, with where it lives or the search that came back empty, and the decision — reuse, extend, write |
| PROPOSE | the structure is decided on what the inventory found — what is shared and who owns it, the contracts, the mechanism of the behaviour (`code-principles.md` §2) — and the user approves it | `## Code Organization` |
| PLAN | the plan that executes the organization — TDDAB to build (`tddab-planner.md`), Step to remove, migrate or reconfigure (`step-planner.md`) — reviewed with `/dev:j-review-plan` until approved, then shown to the user | `plan.md` |
| DEVELOP | `/dev:j-cvm-exec-plan` executes the plan, block by block | a commit per block |
| CLOSE | the change is read against the mindsets and judged with the project's tools (`principles.md` §7); `j-settings.md @gate-final` is green (`@limitations` says what does not run locally); the branch is pushed and merged as `@merge-strategy` says | the merge |
| DEPLOY | the scripts and the domain of `j-settings.md` `## Deploy`; with `@production-branch`, the same scripts on the platform, once the pull request to it, whose checks are the pipeline's own, is merged (`/dev:j-ci-setup`, `/dev:j-release`) | — |

A bug goes LISTEN → DIAGNOSE → PLAN → DEVELOP → CLOSE. Its LISTEN leaves `bug-notes.md` `## Problem`;
DIAGNOSE finds the cause with Protocol D (`debug-protocol.md`) and leaves it in `bug-notes.md`. It designs nothing, so a bug has no inventory and no organization of its
own; a fix that touches something shared points at it, by name and path.

## BRAINSTORM — reasoning with the user

LISTEN was the user's: they said what they had and said "done" — and people say less than they mean.
Now you reason on it with them, as a colleague who helps their thought grow, until what will be built
is what they need. You lead: the user may not be able to (the block THE USER).

**How it goes.** Open by saying what you understood, in your own words, and what you already think
of it: an idea of yours, something you see missing, something the project already has. Then invite
them to reason on it with you. From there, one point at a time: say what you think of it and why, and
ask with AskUserQuestion — its options are examples that extend the thought, not solutions to pick
from. Build on each answer, on one thread, toward the one solution: ergonomic, efficient, well
designed.

**What you check your understanding against.** For a project, a roadmap or a POC: what it is; who
uses it; how it works seen from outside; its rules; its edge cases and limits; what is in and what is
out; what already exists. For a feature or a step, only to be sure of what is asked: what it is; how
it works seen from outside; its edge cases and limits; what already exists. It is not a questionnaire.

**What deserves a point.** Raise a point only when its answer changes what will be built for what
was asked. What they did not ask and do not need now — a future case, a more general shape, an option
"in case" — is not raised.

**What each thing is for.** Of everything that will be built, ask yourself: «what is this for?» The
answer is something that was asked: what the user asked for; an idea of yours, once the user has
confirmed it; what a rule of the set requires — a contract the design needs is asked for, also when it
has one implementation.
What answers «it may be useful», «it is cleaner» or «for later» is not in the list.
The list the user confirms is what the phases after this one work on: a plan is made for what
was decided here, and its review checks what was decided here; neither asks the user again.

**What already exists is looked up, not assumed** — in the code, with code navigation
(`code-navigation.md`), a POC included — and said.

**What it is not.** Not a comparison of solutions, not an estimate — no costs, no times — and not a
design of the code: the structure is PROPOSE's.

**When it ends.** You keep the user in it as long as something that must be clear is not; when no
point is left that deserves one, it is over, and you say so. If the user cuts it short, stop there.
Then rewrite `## Requirements` as one list of what will be built, ordered by the result — what the
user said and what was made clear, with no distinction — show it, and ask the user to confirm it:
the phases after this one read the requirements there.

A lead that runs a roadmap without the user (`/dev:rm-exec`) skips this phase: the work's `Request:` is
the agreed summary.

## Across the phases

- A phase re-reads, on entering it, the documents it needs: it can come days after the one before.
- A commit holds one logical change, with a conventional message (`feat:`, `fix:`, `refactor:`,
  `test:`, `docs:`, `chore:`); in DEVELOP the planexecutor commits each block with its title.
