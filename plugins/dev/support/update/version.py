"""Where a project stands against the set it uses, and the update entries it has still to run.

Run from the project's root: `python3 <path>/version.py` (`python` where `python3` does not answer),
through the path the project sees — `.claude/support/update/version.py` in a submodule's setup,
`${CLAUDE_PLUGIN_ROOT}/support/update/version.py` in the plugin.

The installed version is the `VERSION` of the set's root, found from this file's REAL location, which
follows a symbolic link and a Windows junction; the walk upwards stops at the project, so a copy of the
set inside the project (a copied setup) never reads the project's own `VERSION` and is `unknown`.
The project's version is `@set-version:` of its `j-settings.md`.

Output, one item per line:
    installed <X.Y.Z|unknown>
    project <X.Y.Z|none>
    entry <absolute path>        one per entry to run, in version order
Exit code: 2 when the installed version is unknown; 1 when the project is behind — older than the
installed version, with entries to run or none, or with no version; 0 otherwise (up to date, or the
project newer than the set).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ENTRIES = Path(__file__).resolve().parent / "entries"
SETTINGS = "j-settings.md"
SET_VERSION_KEY = "@set-version:"
VERSION_FILE = "VERSION"
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
EXIT_CURRENT, EXIT_BEHIND, EXIT_UNKNOWN = 0, 1, 2


@dataclass(frozen=True, order=True)
class Version:
    """A version of the set, `X.Y.Z`, ordered by its numbers."""

    parts: tuple[int, int, int]

    @classmethod
    def parse(cls, text: str) -> Version | None:
        """The version `X.Y.Z` the text holds, spaces around it ignored; None for anything else."""
        found = _VERSION.fullmatch(text.strip())
        if found is None:
            return None
        return cls((int(found.group(1)), int(found.group(2)), int(found.group(3))))

    def __str__(self) -> str:
        return ".".join(str(part) for part in self.parts)


def installed_version(tool: Path, project: Path) -> Version | None:
    """The version of the set the tool belongs to; None when the walk reaches the project or the root."""
    stop = project.resolve()
    folder = tool.resolve().parent
    while folder != stop:
        candidate = folder / VERSION_FILE
        if candidate.is_file():
            return Version.parse(candidate.read_text(encoding="utf-8"))
        if folder.parent == folder:
            return None
        folder = folder.parent
    return None


def project_version(project: Path) -> Version | None:
    """The project's `@set-version`; None when there is no settings file, no such line, or no version."""
    settings = project / SETTINGS
    if not settings.is_file():
        return None
    for line in settings.read_text(encoding="utf-8").splitlines():
        if line.startswith(SET_VERSION_KEY):
            return Version.parse(line[len(SET_VERSION_KEY) :])
    return None


def entries_to_run(entries: Path, project: Version | None, installed: Version) -> tuple[Path, ...]:
    """The entries `<X.Y.Z>.md` newer than the project (all, when it has none) and not newer than the
    installed version, in version order."""
    if not entries.is_dir():
        return ()
    found: list[tuple[Version, Path]] = []
    for path in entries.iterdir():
        if path.suffix != ".md" or not path.is_file():
            continue
        version = Version.parse(path.stem)
        if version is None or version > installed:
            continue
        if project is not None and version <= project:
            continue
        found.append((version, path))
    return tuple(path for _, path in sorted(found))


def main() -> int:
    """Print where the project in the current folder stands; the exit code says what is to do."""
    project = Path.cwd()
    installed = installed_version(Path(__file__), project)
    recorded = project_version(project)
    print(f"installed {installed if installed is not None else 'unknown'}")
    print(f"project {recorded if recorded is not None else 'none'}")
    if installed is None:
        return EXIT_UNKNOWN
    to_run = entries_to_run(ENTRIES, recorded, installed)
    for path in to_run:
        print(f"entry {path}")
    return EXIT_BEHIND if recorded is None or recorded < installed else EXIT_CURRENT


if __name__ == "__main__":
    sys.exit(main())
