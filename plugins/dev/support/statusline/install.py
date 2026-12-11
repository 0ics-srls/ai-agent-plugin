#!/usr/bin/env python3
"""The switch of the status line: it puts the key `statusLine` in a settings file of Claude Code, or
takes it out, and keeps the rest of the file as it is.

usage: install.py on|off|status [project|user]
       install.py default

Run in the project's root folder.
- project: `.claude/settings.local.json` — this project on this machine, not committed — with the
  absolute path of the project's `.claude/support/statusline/statusline.py`. Where the set is not in
  the project (a plugin), this scope is refused.
- user: `~/.claude/settings.json` — every repository of this user — with a copy of the script in
  `~/.claude/statusline-cvm.py`.
- no scope: the project when the set is in it, the user otherwise.
- default, for the setup: on, unless a status line is already set at any level or it was switched off
  in this project (`.claude/statusline.off`, which `off project` leaves) — its line says that `on`
  shows ours beside another one.

A status line that is not ours is never lost: `on` saves its command in the chain file
(`.claude/statusline-cvm.chain.json`, under the project or the home) before ours takes its place, and
ours runs it beside itself. `off` puts back what ours replaced, as it was, and deletes the chain file;
when another tool rewrote the key meanwhile, `off` deletes the chain file alone.
Every answer is a line that starts with `status line:`. Exit: 0 done or nothing to do, 1 refused (the line says why), 2 usage.
Standard library only, Python 3.9 and later.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from statusline import Chain, read_chain, write_chain  # the chain file's one type and reader, beside this file

USAGE = "usage: install.py on|off|status [project|user]\n       install.py default"
SAYS = "status line:"
KEY = "statusLine"
PROJECT_SCRIPT = Path(".claude/support/statusline/statusline.py")
USER_SCRIPT = Path(".claude/statusline-cvm.py")  # under the home
OUR_SCRIPTS = (PROJECT_SCRIPT.as_posix().removeprefix(".claude/"), USER_SCRIPT.name)  # what our command names
OFF_MARK = Path(".claude/statusline.off")  # `off project` leaves it: the setup's default respects it
CHAIN_FILE = Path(".claude/statusline-cvm.chain.json")  # under the project or the home: what ours runs beside it
EXIT_DONE, EXIT_REFUSED, EXIT_USAGE = 0, 1, 2
# The keys of a status line that say how Claude Code runs it: ours runs the chained one, so ours takes them.
CARRIED = ("refreshInterval", "hideVimModeIndicator")
# Claude Code re-runs a status line on the session's events, and they go quiet while a plan's executor works in a
# subagent: ours re-runs on a timer too, every REFRESH_SECONDS, unless the line it chains brings its own.
REFRESH_SECONDS = 10


class Scope(Enum):
    PROJECT = "project"  # <project>/.claude/settings.local.json: this machine, not committed
    USER = "user"  # ~/.claude/settings.json: every repository of this user


class Owner(Enum):
    """Whose status line a settings file holds; the value is how `status` says it."""

    NONE = "off"
    OURS = "on"
    OTHER = "on (another status line)"


@dataclass(frozen=True)
class Target:
    """Where a scope's status line is written, and what it runs."""

    scope: Scope
    settings: Path  # the file that gets the key
    shown: str  # that file, as the answers name it
    script: Path  # the script the command runs
    chain: Path  # the chain file the command names
    command: str  # the whole command line


@dataclass(frozen=True)
class Level:
    """A settings file Claude Code reads, highest first."""

    name: str
    settings: Path
    shown: str
    chain: Path | None  # the chain file of ours at this level; None where ours is never written


@dataclass(frozen=True)
class Chained:
    """What ours runs beside it, and the keys of that status line ours takes for it."""

    chain: Chain
    carried: dict[str, object]


class Refused(Exception):
    """The switch did nothing, and its message says why."""


def interpreter() -> str:
    """The Python the status line's command names: the one found on the PATH."""
    return "python3" if shutil.which("python3") else "python"


def target(scope: Scope, project: Path, home: Path) -> Target:
    if scope is Scope.PROJECT:
        script = (project / PROJECT_SCRIPT).absolute()
        chain = (project / CHAIN_FILE).absolute()
        return Target(
            scope=scope,
            settings=project / ".claude" / "settings.local.json",
            shown=".claude/settings.local.json",
            script=script,
            chain=chain,
            command=f'{interpreter()} "{script.as_posix()}" --chain "{chain.as_posix()}"',
        )
    return Target(
        scope=scope,
        settings=home / ".claude" / "settings.json",
        shown="~/.claude/settings.json",
        script=home / USER_SCRIPT,
        chain=home / CHAIN_FILE,
        command=f"{interpreter()} ~/{USER_SCRIPT.as_posix()} --chain ~/{CHAIN_FILE.as_posix()}",
    )


def levels(project: Path, home: Path) -> tuple[Level, ...]:
    """The three files that can hold a status line, in the order Claude Code prefers them."""
    return (
        Level("local", project / ".claude" / "settings.local.json", ".claude/settings.local.json", project / CHAIN_FILE),
        Level("project", project / ".claude" / "settings.json", ".claude/settings.json", None),
        Level("user", home / ".claude" / "settings.json", "~/.claude/settings.json", home / CHAIN_FILE),
    )


def levels_down_from(scope: Scope, project: Path, home: Path) -> tuple[Level, ...]:
    """The levels a status line of this scope covers: its own and those under it."""
    every = levels(project, home)
    return every if scope is Scope.PROJECT else every[-1:]


def default_scope(project: Path) -> Scope:
    return Scope.PROJECT if (project / PROJECT_SCRIPT).is_file() else Scope.USER


def read_settings(path: Path, shown: str) -> dict[str, object]:
    """The settings of a file, `{}` when it is missing; the tree is the user's and is kept as it is."""
    if not path.exists():
        return {}
    try:
        tree: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"kept — {shown} cannot be read as JSON ({error})") from error
    if not isinstance(tree, dict):
        raise Refused(f"kept — {shown} is not a JSON object")
    return tree


def command_in(settings: dict[str, object]) -> str:
    """The command of the status line the settings hold; "" when there is none or it is not text."""
    status_line = settings.get(KEY)
    command = status_line.get("command") if isinstance(status_line, dict) else None
    return command if isinstance(command, str) else ""


def carried_in(status_line: object) -> dict[str, object]:
    """The keys of CARRIED a status line value has, as they are; none when it is not an object."""
    if not isinstance(status_line, dict):
        return {}
    return {key: status_line[key] for key in CARRIED if key in status_line}


def owner_of(settings: dict[str, object]) -> Owner:
    """Whose status line the settings hold; with command_in and carried_in, the only functions that look
    inside the key."""
    if KEY not in settings:
        return Owner.NONE
    if any(script in command_in(settings) for script in OUR_SCRIPTS):
        return Owner.OURS
    return Owner.OTHER


def write_settings(path: Path, settings: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def chained_for(where: Target, project: Path, home: Path) -> Chained | None:
    """What ours runs beside it: the status line Claude Code would use without ours — the first one from
    the target's level down. A chain of ours that holds the line it replaced passes it on; one without
    names a line that still lives below, which is read again."""
    for level in levels_down_from(where.scope, project, home):
        settings = read_settings(level.settings, level.shown)
        owner = owner_of(settings)
        same_file = level.settings == where.settings
        if owner is Owner.OTHER:
            command = command_in(settings)
            if not command.strip():
                raise Refused(f"kept — {level.shown} has a status line with no command to run beside ours")
            line = settings[KEY]
            return Chained(Chain(command=command, restore=line if same_file else None), carried_in(line))
        chain = read_chain(level.chain) if owner is Owner.OURS and level.chain is not None else None
        if chain is not None and chain.restore is not None:
            restore = chain.restore if same_file else None
            return Chained(Chain(command=chain.command, restore=restore), carried_in(chain.restore))
    return None


def turn_on(where: Target, project: Path, home: Path) -> str:
    settings = read_settings(where.settings, where.shown)
    if where.scope is Scope.PROJECT and not where.script.is_file():
        raise Refused(
            f"not turned on — {PROJECT_SCRIPT.as_posix()} is not in this project (the set is a plugin): use: on user"
        )
    chained = chained_for(where, project, home)
    if where.scope is Scope.USER:
        where.script.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(__file__).resolve().parent / PROJECT_SCRIPT.name, where.script)
    else:
        (project / OFF_MARK).unlink(missing_ok=True)
    # The other status line is saved before ours takes its place: it is never lost.
    if chained is None:
        where.chain.unlink(missing_ok=True)
    else:
        write_chain(where.chain, chained.chain)
    carried = chained.carried if chained is not None else {}
    wanted: dict[str, object] = {
        "type": "command",
        "command": where.command,
        "padding": 0,
        "refreshInterval": REFRESH_SECONDS,
        **carried,
    }
    if settings.get(KEY) != wanted:
        settings[KEY] = wanted
        write_settings(where.settings, settings)
    said = f"on ({where.scope.value}) — {where.shown}"
    return said if chained is None else f"{said} (chained: {chained.chain.command})"


def turn_off(where: Target, project: Path) -> str:
    settings = read_settings(where.settings, where.shown)
    owner = owner_of(settings)
    if owner is Owner.OTHER and not where.chain.exists():
        raise Refused(f"kept — {where.shown} has another status line, and it is not removed")
    said = f"off ({where.scope.value})"
    if owner is Owner.OURS:
        chain = read_chain(where.chain)
        if chain is not None and chain.restore is not None:
            settings[KEY] = chain.restore
            said = f"{said} — {where.shown} has back the status line ours replaced"
        else:
            del settings[KEY]
        write_settings(where.settings, settings)
    elif owner is Owner.OTHER:
        said = f"{said} — {where.shown} has another status line, kept; the chain an earlier on left is removed"
    where.chain.unlink(missing_ok=True)
    if where.scope is Scope.USER:
        where.script.unlink(missing_ok=True)
    else:
        (project / OFF_MARK).parent.mkdir(parents=True, exist_ok=True)
        (project / OFF_MARK).write_text("", encoding="utf-8")
    return said


def chain_note(level: Level, owner: Owner) -> str:
    """What `status` adds about a level's chain file: the command ours runs, or a file left over."""
    if level.chain is None or not level.chain.exists():
        return ""
    if owner is not Owner.OURS:
        return f"; {CHAIN_FILE.name} is left over from an earlier on: off removes it"
    chain = read_chain(level.chain)
    return f" (chained: {chain.command})" if chain is not None else ""


def status(project: Path, home: Path) -> list[str]:
    """One line per level, then the level Claude Code uses: the highest that has a status line."""
    lines = []
    used = ""
    for level in levels(project, home):
        owner = owner_of(read_settings(level.settings, level.shown))
        lines.append(f"{level.name} ({level.shown}) — {owner.value}{chain_note(level, owner)}")
        if owner is not Owner.NONE and not used:
            used = level.name
    lines.append(f"Claude Code uses {used}" if used else "off")
    return lines


def given_the_timer(level: Level) -> str:
    """Ours, written before it refreshed itself, gets the timer and nothing else; it is kept as it is."""
    settings = read_settings(level.settings, level.shown)
    status_line = settings.get(KEY)
    if not isinstance(status_line, dict) or "refreshInterval" in status_line:
        return f"kept — {level.shown} already has a status line"
    status_line["refreshInterval"] = REFRESH_SECONDS
    write_settings(level.settings, settings)
    return f"kept — {level.shown} already has a status line; it now refreshes every {REFRESH_SECONDS} s"


def default(project: Path, home: Path) -> str:
    """What the setup asks: on, unless somebody already decided."""
    if (project / OFF_MARK).exists():
        return f"not turned on — switched off in this project ({OFF_MARK.as_posix()})"
    for level in levels(project, home):
        owner = owner_of(read_settings(level.settings, level.shown))
        if owner is Owner.OTHER:
            return f"kept — {level.shown} has another status line; on shows ours beside it"
        if owner is Owner.OURS:
            return given_the_timer(level)
    return turn_on(target(default_scope(project), project, home), project, home)


def answer(args: list[str], project: Path, home: Path) -> list[str] | None:
    """The lines the switch says for a command line; None when the command line is not one of ours."""
    if args == ["default"]:
        return [default(project, home)]
    if not args or len(args) > 2 or args[0] not in ("on", "off", "status"):
        return None
    if len(args) == 2 and args[1] not in (Scope.PROJECT.value, Scope.USER.value):
        return None
    if args[0] == "status":
        return status(project, home)
    scope = Scope(args[1]) if len(args) == 2 else default_scope(project)
    where = target(scope, project, home)
    return [turn_on(where, project, home) if args[0] == "on" else turn_off(where, project)]


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        lines = answer(sys.argv[1:], Path.cwd(), Path.home())
    except Refused as refused:
        print(f"{SAYS} {refused}")
        return EXIT_REFUSED
    if lines is None:
        print(USAGE)
        return EXIT_USAGE
    for line in lines:
        print(f"{SAYS} {line}")
    return EXIT_DONE


if __name__ == "__main__":
    sys.exit(main())
