#!/usr/bin/env python3
"""Claude Code status line: the git branch, the model, and the CVM's progress while a plan runs.

Claude Code starts this script with the session as JSON on stdin and shows the lines it prints.
While the CVM planexecutor executes a plan of the project, the line has a bar: the completed blocks,
the current block N/M with its id, and the phase the planexecutor's log says — for a TDDAB plan and
for a Step plan, in the log of cvm-server 3.0.0 and in the one after it, told apart by `.cvm/uplan.json`.
With no execution, or a completed one, the branch and the model alone.
With `--chain <file>`, it first runs the status line the chain file names, with the same stdin, and
shows what that one prints within CHAIN_WAIT above its own line.
When the project's `j-settings.md` is behind the set installed beside this script (or names no version),
the line ends with `⚠ set <project's> → <installed>: /j-update`, as the set's `update/version.py` says it;
a copy of this file alone, with no `update/` beside its folder, draws no such part.

The files of `.cvm/` are the CVM's: each is read once, by a reader that maps it into the types below.
The chain file — the status line ours runs beside it, written by `install.py` — has its type and its
reader here, because this file is copied alone for the user.
Standard library only, Python 3.9 and later. It exits 0 on every path: a status line that fails
blanks the terminal's line.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

BAR_WIDTH = 14
CHAIN_WAIT = 0.3  # seconds the chained command's lines are waited for, as Starship's command_timeout
ERROR_WIDTH = 60
GIT_BASH_VARIABLE = "CLAUDE_CODE_GIT_BASH_PATH"  # where Claude Code's setup tells it Git Bash is
POWERSHELL: tuple[str, ...] = ("powershell", "-NoProfile", "-Command")
PLANEXECUTOR = "planexecutor"
RESET = "\033[0m"
DIM = "\033[2m"
BOLD = "\033[1m"
ORANGE = "\033[38;5;166m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
WARN = "\033[38;5;214m"
VERSION_TOOL = Path(__file__).resolve().parent.parent / "update" / "version.py"
VERSION_WAIT = 2  # seconds version.py is given
EXIT_BEHIND = 1  # version.py: the project is behind, or names no version


class PlanType(Enum):
    TDDAB = "tddab"
    STEP = "step"


class Protocol(Enum):
    """The log the planexecutor writes: which cvm-server executes the plan."""

    V1 = "v1"  # cvm-server 3.0.0: VERIFY, RE-VERIFY, CROSS-CHECK
    V2 = "v2"  # after 3.0.0: GREEN-GATE and VERIFY judged on JSON, MB and COMMIT silent


class Phase(Enum):
    """Where the planexecutor is in a block; the value is the label shown in brackets."""

    STARTING = "starting"
    RED = "RED"
    GREEN = "GREEN"
    GREEN_GATE = "GREEN-GATE"  # V2 only; CROSS_CHECK is V1's
    EXECUTE = "EXECUTE"
    VERIFY = "VERIFY"
    FIX = "FIX"
    CROSS_CHECK = "CROSS-CHECK"
    COMMIT = "MB+COMMIT"
    NEXT = "next block"
    FINAL = "FINAL REVIEW"


PHASE_COLOUR = {
    Phase.RED: RED,
    Phase.GREEN: GREEN,
    Phase.GREEN_GATE: CYAN,
    Phase.EXECUTE: GREEN,
    Phase.VERIFY: CYAN,
    Phase.FIX: YELLOW,
    Phase.CROSS_CHECK: CYAN,
    Phase.COMMIT: GREEN,
    Phase.FINAL: CYAN,
}


@dataclass(frozen=True)
class Rule:
    """A line of the planexecutor's log, and the phase it means."""

    prefix: str  # how the line starts
    phase: Phase
    passed: str = ""  # when set, `phase` holds only if the text after the first ":" has it
    failed: Phase = Phase.FIX  # ... and this one otherwise


# For each log, the lines both kinds of plan write, then each kind's own. The first rule whose prefix
# matches wins.
COMMON_V1: tuple[Rule, ...] = (
    Rule("=== ALL ", Phase.FINAL),
    Rule("Block ", Phase.NEXT),  # "Block <id> COMPLETED (n/m)"
    Rule("Fix attempt", Phase.FIX),
)
RULES_V1: dict[PlanType, tuple[Rule, ...]] = {
    PlanType.TDDAB: (
        *COMMON_V1,
        Rule("=== Block ", Phase.RED),
        Rule("RED done", Phase.GREEN),
        Rule("GREEN done", Phase.VERIFY),
        Rule("VERIFY result", Phase.CROSS_CHECK, passed="passed"),
        Rule("RE-VERIFY result", Phase.CROSS_CHECK, passed="passed"),
        Rule("CROSS-CHECK invalid", Phase.CROSS_CHECK),
        Rule("CROSS-CHECK result", Phase.COMMIT, passed="passed=true"),
        Rule("CROSS-CHECK failed", Phase.FIX),
        Rule("CROSS-CHECK re-verify failed", Phase.FIX),
    ),
    PlanType.STEP: (
        *COMMON_V1,
        Rule("=== Block ", Phase.EXECUTE),
        Rule("EXECUTE done", Phase.VERIFY),
        Rule("VERIFY result", Phase.COMMIT, passed="passed"),
        Rule("RE-VERIFY result", Phase.COMMIT, passed="passed"),
    ),
}
# V2 logs nothing between a failed gate and the gate asked again: FIX holds until then.
COMMON_V2: tuple[Rule, ...] = (
    Rule("=== ALL ", Phase.FINAL),
    Rule("Block ", Phase.NEXT),  # "Block <id> COMPLETED (n/m)"
    Rule("VERIFY answer not accepted", Phase.VERIFY),
    Rule("VERIFY failed", Phase.FIX),
    Rule("VERIFY passed", Phase.COMMIT),  # MB and COMMIT log nothing
)
RULES_V2: dict[PlanType, tuple[Rule, ...]] = {
    PlanType.TDDAB: (
        *COMMON_V2,
        Rule("=== Block ", Phase.RED),
        Rule("RED done", Phase.GREEN),
        Rule("GREEN done", Phase.GREEN_GATE),
        Rule("GREEN-GATE answer not accepted", Phase.GREEN_GATE),
        Rule("GREEN-GATE failed", Phase.FIX),
        Rule("GREEN-GATE passed", Phase.VERIFY),
    ),
    PlanType.STEP: (
        *COMMON_V2,
        Rule("=== Block ", Phase.EXECUTE),
        Rule("EXECUTE done", Phase.VERIFY),
    ),
}
RULES: dict[Protocol, dict[PlanType, tuple[Rule, ...]]] = {Protocol.V1: RULES_V1, Protocol.V2: RULES_V2}


@dataclass(frozen=True)
class Session:
    """What Claude Code says of the session."""

    project: Path
    model: str  # "" when the session does not say


@dataclass(frozen=True)
class Execution:
    """The planexecutor's current execution, not completed."""

    plan_type: PlanType
    progress: tuple[int, int] | None  # (current, total); None when it is not "N/M"
    state: str
    log: tuple[str, ...]
    error: str  # "" when there is none


@dataclass(frozen=True)
class Plan:
    """The plan the CVM parsed last, and the blocks it marked completed."""

    block_ids: tuple[str, ...]
    done_ids: frozenset[str]  # the ids of uplan-progress.json, whoever's they are
    protocol: Protocol  # V2 when the first block of uplan.json has "successItems" (the V2 parsePlan's)


# ------------------------------------------------------------------ the readers
# The only functions that see a parsed tree. A file that is missing, unreadable or of the wrong kind
# is read as missing: the line is drawn with what is there.


def _load(path: Path) -> object:
    try:
        tree: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return tree


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _fraction(text: str) -> tuple[int, int] | None:
    current, slash, total = text.partition("/")
    if not slash or not current.isdigit() or not total.isdigit():
        return None
    return int(current), int(total)


def read_session(text: str) -> Session:
    try:
        tree: object = json.loads(text)
    except ValueError:
        tree = None
    if not isinstance(tree, dict):
        return Session(Path(), "")
    workspace = tree.get("workspace")
    project = _text(workspace.get("project_dir")) if isinstance(workspace, dict) else ""
    model = tree.get("model")
    return Session(
        project=Path(project or _text(tree.get("cwd")) or "."),
        model=_text(model.get("display_name")) if isinstance(model, dict) else "",
    )


def read_execution(cvm: Path) -> Execution | None:
    metadata = _load(cvm / "metadata.json")
    current = _text(metadata.get("currentExecutionId")) if isinstance(metadata, dict) else ""
    if not current:
        return None
    run = _load(cvm / "executions" / f"{current}.json")
    if not isinstance(run, dict) or run.get("programId") != PLANEXECUTOR:
        return None
    if run.get("state") == "COMPLETED" or run.get("status") == "complete":
        return None
    variables = run.get("variables")
    plan_type = _text(variables.get("planType")) if isinstance(variables, dict) else ""
    progress = _text(variables.get("progress")) if isinstance(variables, dict) else ""
    output = run.get("output")
    return Execution(
        plan_type=PlanType.STEP if plan_type == PlanType.STEP.value else PlanType.TDDAB,
        progress=_fraction(progress),
        state=_text(run.get("state")) or "?",
        log=tuple(_text(line) for line in output) if isinstance(output, list) else (),
        error=_text(run.get("error")),
    )


def read_plan(cvm: Path) -> Plan:
    plan = _load(cvm / "uplan.json")
    blocks = plan.get("blocks") if isinstance(plan, dict) else None
    done = _load(cvm / "uplan-progress.json")
    first = blocks[0] if isinstance(blocks, list) and blocks else None
    return Plan(
        block_ids=tuple(
            _text(block.get("id")) for block in blocks if isinstance(block, dict)
        ) if isinstance(blocks, list) else (),
        done_ids=frozenset(_text(done_id) for done_id in done) if isinstance(done, list) else frozenset(),
        protocol=Protocol.V2 if isinstance(first, dict) and "successItems" in first else Protocol.V1,
    )


def read_branch(project: Path) -> str:
    """The branch of the project's repository; "" outside one, or without git."""
    try:
        git = subprocess.run(
            ["git", "-C", str(project), "branch", "--show-current"],
            capture_output=True, text=True, timeout=1, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return git.stdout.strip()


@dataclass(frozen=True)
class Chain:
    """The status line ours runs beside it: the file `install.py on` writes and `--chain` names."""

    command: str  # run as Claude Code runs a status line
    restore: object | None  # the `statusLine` value ours replaced in the same file, put back by `off`


def read_chain(path: Path) -> Chain | None:
    """The chain a file holds; None when it is missing, unreadable, or has no command to run."""
    tree = _load(path)
    if not isinstance(tree, dict):
        return None
    command = tree.get("command")
    if not isinstance(command, str) or not command.strip():
        return None
    return Chain(command=command, restore=tree.get("restore"))


def write_chain(path: Path, chain: Chain) -> None:
    """The chain as its file: `restore` only when there is one."""
    tree: dict[str, object] = {"command": chain.command}
    if chain.restore is not None:
        tree["restore"] = chain.restore
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tree, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ the line


def phase_of(log: tuple[str, ...], plan_type: PlanType, protocol: Protocol) -> Phase:
    """The last line of the log that a rule of that log knows decides."""
    for line in reversed(log):
        for rule in RULES[protocol][plan_type]:
            if line.startswith(rule.prefix):
                if not rule.passed:
                    return rule.phase
                verdict = line.split(":", 1)[-1].lower()
                return rule.phase if rule.passed in verdict else rule.failed
    return Phase.STARTING


def done_count(plan: Plan, current: int) -> int:
    """The completed blocks of this plan; by the current block when the progress is another plan's."""
    ours = plan.done_ids.intersection(plan.block_ids)
    if ours or plan.done_ids.issubset(plan.block_ids):
        return len(ours)
    return max(current - 1, 0)


def bar(done: int, total: int) -> str:
    filled = min(round(BAR_WIDTH * done / total), BAR_WIDTH) if total else 0
    return f"{ORANGE}{'█' * filled}{DIM}{'░' * (BAR_WIDTH - filled)}{RESET}"


def cvm_part(execution: Execution, plan: Plan) -> str:
    if execution.progress is None:
        return f"{DIM}cvm: {execution.state}{RESET}"
    current, total = execution.progress
    block_id = plan.block_ids[current - 1] if 0 < current <= len(plan.block_ids) else "?"
    phase = phase_of(execution.log, execution.plan_type, plan.protocol)
    error = execution.error
    if len(error) > ERROR_WIDTH:
        error = error[:ERROR_WIDTH] + "…"
    shown_error = f" {RED}✗ {error}{RESET}" if error else ""
    return (
        f"{bar(done_count(plan, current), total)} {BOLD}{current}/{total}{RESET} {block_id} "
        f"{PHASE_COLOUR.get(phase, DIM)}[{phase.value}]{RESET}{shown_error}"
    )


def render(session: Session, branch: str, execution: Execution | None, plan: Plan) -> str:
    parts = []
    if branch:
        parts.append(f"{DIM}⎇ {branch}{RESET}")
    if session.model:
        parts.append(f"{DIM}{session.model}{RESET}")
    if execution is not None:
        parts.append(cvm_part(execution, plan))
    return "  ".join(parts)


def update_part(project: Path) -> str:
    """`⚠ set <project's> → <installed>: /j-update` when version.py says the project is behind; "" when
    the project has no `j-settings.md`, when version.py is not beside this file, and on any other answer."""
    if not (project / "j-settings.md").is_file() or not VERSION_TOOL.is_file():
        return ""
    try:
        done = subprocess.run(
            [sys.executable, str(VERSION_TOOL)],
            cwd=project, capture_output=True, timeout=VERSION_WAIT, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode != EXIT_BEHIND:
        return ""
    said: dict[str, str] = {}
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        key, _, value = line.partition(" ")
        said.setdefault(key, value.strip())
    installed, recorded = said.get("installed", ""), said.get("project", "")
    if not installed or not recorded:
        return ""
    return f"{WARN}⚠ set {recorded} → {installed}: /j-update{RESET}"


def windows_shell(environ: Mapping[str, str], git: str | None) -> list[str]:
    """The shell Claude Code runs a status line in on Windows, as the argv that precedes the command:
    "through Git Bash when Git Bash is installed, or through PowerShell when Git Bash is absent"
    (code.claude.com/docs/en/statusline). `bash` is not looked up on the PATH: it can be WSL's."""
    chosen = environ.get(GIT_BASH_VARIABLE)
    if chosen:
        return [chosen, "-c"]
    if git is not None:
        bash = Path(git).parent.parent / "bin" / "bash.exe"  # <Git>\cmd\git.exe → <Git>\bin\bash.exe
        if bash.is_file():
            return [str(bash), "-c"]
    return list(POWERSHELL)


def _start(command: str) -> subprocess.Popen[bytes]:
    """The command, started as Claude Code starts a status line, in a process of its own: Claude Code
    cancels our script at its next update, and the command goes on to its end."""
    if sys.platform == "win32":
        return subprocess.Popen(
            [*windows_shell(os.environ, shutil.which("git")), command],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            # Not DETACHED_PROCESS: a console program it starts would open a window at every refresh.
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    return subprocess.Popen(
        ["/bin/sh", "-c", command], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, start_new_session=True,
    )


def chained_output(chain: Chain, payload: bytes) -> str:
    """What the chained command prints within CHAIN_WAIT, given our stdin; "" when it prints nothing in
    time or cannot start. It is never stopped."""
    try:
        output, _ = _start(chain.command).communicate(payload, timeout=CHAIN_WAIT)
    except (subprocess.TimeoutExpired, OSError):
        return ""
    return output.decode("utf-8", "replace").rstrip("\r\n")


def chain_of(args: list[str]) -> Chain | None:
    """The chain the command line names (`--chain <file>`); anything else names none."""
    if len(args) != 2 or args[0] != "--chain":
        return None
    return read_chain(Path(args[1]).expanduser())


def main() -> None:
    # The system's encoding on Windows (cp1252) cannot write the bar; the session is read as bytes,
    # passed as they are to the chained command, and decoded as UTF-8 for ours.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    payload = sys.stdin.buffer.read()
    chain = chain_of(sys.argv[1:])
    theirs = chained_output(chain, payload) if chain is not None else ""
    session = read_session(payload.decode("utf-8", "replace"))
    cvm = session.project / ".cvm"
    ours = render(session, read_branch(session.project), read_execution(cvm), read_plan(cvm))
    ours = "  ".join(part for part in (ours, update_part(session.project)) if part)
    print("\n".join(line for line in (theirs, ours) if line))


if __name__ == "__main__":
    main()
