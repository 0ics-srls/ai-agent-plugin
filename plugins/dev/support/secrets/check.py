"""Whether the secrets of `.00-secrets/` are safe in git, and the git-crypt lines of `.gitattributes`
put right.

`.gitattributes` is last-match-wins: an end-of-line rule written after the git-crypt lines (`* text=auto`,
`*.env text eol=lf`) turns `text` on again for the secrets, git converts the git-crypt ciphertext, its HMAC
breaks and the secret can never be decrypted. So the git-crypt lines carry `-text` and stand at the END.

Run from the project's root: `python3 <path>/check.py [--fix]` (`python` where `python3` does not
answer). With `--fix` the git-crypt lines of `.gitattributes` are removed wherever they are and written
again, with `-text`, as its last two lines; the file's own newline is kept, and a file already right is not
written. Then, without or with `--fix`:
- every tracked secret is asked to git with `git check-attr text eol`: one treated as text — `text` set or
  `auto`, or `text` unspecified with an `eol` (which converts as well) — is reported;
- every secret committed at HEAD is given to `git-crypt smudge`: one that does not decrypt is reported.
  A locked repository, or one without git-crypt installed, is said and not checked.

Output: one line per finding, `✓` right, `✗` wrong, `•` a note. Exit code: 1 when any finding is wrong,
0 otherwise. No key is read and no plaintext is printed: what `git-crypt smudge` decrypts is discarded.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

LINES = (".00-secrets/** filter=git-crypt diff=git-crypt -text", ".00-secrets/README.md !filter !diff")
OWNED = frozenset(line.split()[0] for line in LINES)
SECRETS = ".00-secrets"
README = ".00-secrets/README.md"
ATTRIBUTES = ".gitattributes"
TEXT_ON = frozenset({"set", "auto"})
EOL_SET = frozenset({"lf", "crlf"})  # converts too when `text` is unspecified, not when it is unset
EXIT_SAFE, EXIT_UNSAFE = 0, 1


class Mark(Enum):
    """What a finding says: right, wrong, or a note."""

    OK = "✓"
    BAD = "✗"
    NOTE = "•"


@dataclass(frozen=True)
class Finding:
    """One line of the output."""

    mark: Mark
    text: str

    def __str__(self) -> str:
        return f"{self.mark.value} {self.text}"


class GitError(Exception):
    """A git command the check needs did not succeed."""


def git(project: Path, *args: str, stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    """Run git on the project; its result, whatever its exit code."""
    return subprocess.run(["git", "-C", str(project), *args], input=stdin, capture_output=True, check=False)


def git_out(project: Path, *args: str) -> bytes:
    """Run git on the project; its stdout, or GitError with what it said."""
    done = git(project, *args)
    if done.returncode != 0:
        said = done.stderr.decode("utf-8", "replace").strip()
        raise GitError(f"git {' '.join(args)} exited {done.returncode}: {said}")
    return done.stdout


def first_field(line: str) -> str:
    """The pattern of a line of `.gitattributes`; empty for a blank line."""
    fields = line.split()
    return fields[0] if fields else ""


def in_scope(project: Path) -> bool:
    """git-crypt set up in the repository, or a line of `.gitattributes` about `.00-secrets/`."""
    common = Path(git_out(project, "rev-parse", "--git-common-dir").decode("utf-8").strip())
    if not common.is_absolute():
        common = project / common
    if (common / "git-crypt").is_dir():
        return True
    attributes = project / ATTRIBUTES
    if not attributes.is_file():
        return False
    lines = attributes.read_text(encoding="utf-8").splitlines()
    return any(first_field(line).startswith(f"{SECRETS}/") for line in lines)


def fix_attributes(project: Path) -> Finding:
    """The git-crypt lines removed wherever they are and appended, with `-text`; the newline kept."""
    attributes = project / ATTRIBUTES
    before = attributes.read_bytes() if attributes.is_file() else b""
    text = before.decode("utf-8")
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    kept = [line.rstrip("\r\n") for line in lines if first_field(line) not in OWNED]
    after = newline.join([*kept, *LINES]).encode("utf-8") + newline.encode("utf-8")
    if after == before:
        return Finding(Mark.OK, f"{ATTRIBUTES}: the git-crypt lines are last, with -text")
    attributes.write_bytes(after)
    return Finding(Mark.OK, f"{ATTRIBUTES}: the git-crypt lines put last, with -text")


def tracked_secrets(project: Path) -> tuple[str, ...]:
    """The files git tracks under `.00-secrets/`, but its README."""
    names = git_out(project, "ls-files", "-z", "--", SECRETS).decode("utf-8").split("\0")
    return tuple(name for name in names if name and name != README)


def text_findings(project: Path, files: tuple[str, ...]) -> tuple[Finding, ...]:
    """A secret git converts as text, one finding each; one right finding when none is."""
    if not files:
        return ()
    fields = git_out(project, "check-attr", "-z", "text", "eol", "--", *files).decode("utf-8").split("\0")
    # -z: path, attribute, value — for each file, its `text` then its `eol`
    values: dict[str, dict[str, str]] = {}
    for at in range(0, len(fields) - 2, 3):
        values.setdefault(fields[at], {})[fields[at + 1]] = fields[at + 2]
    wrong = tuple(
        Finding(Mark.BAD, f"{name} treated as text")
        for name in files
        if converted(values.get(name, {}).get("text", ""), values.get(name, {}).get("eol", ""))
    )
    return wrong or (Finding(Mark.OK, "no secret is treated as text"),)


def converted(text: str, eol: str) -> bool:
    """Whether git converts the line endings of a file with these values of `text` and `eol`."""
    return text in TEXT_ON or (text == "unspecified" and eol in EOL_SET)


def committed_at_head(project: Path) -> frozenset[str]:
    """The files under `.00-secrets/` of the commit at HEAD; none before the first commit."""
    if git(project, "rev-parse", "--verify", "--quiet", "HEAD").returncode != 0:
        return frozenset()
    names = git_out(project, "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", SECRETS).decode("utf-8")
    return frozenset(name for name in names.split("\0") if name)


def decrypt_findings(project: Path, files: tuple[str, ...]) -> tuple[Finding, ...]:
    """A committed secret git-crypt cannot decrypt, one finding each; the output decrypted is discarded."""
    if git(project, "config", "--get", "filter.git-crypt.smudge").returncode != 0:
        return (Finding(Mark.NOTE, "locked: decryption not checked"),)
    if shutil.which("git-crypt") is None:
        return (Finding(Mark.NOTE, "git-crypt not found: decryption not checked"),)
    at_head = committed_at_head(project)
    wrong: list[Finding] = []
    for name in files:
        if name not in at_head:
            continue
        blob = git_out(project, "cat-file", "-p", f"HEAD:{name}")
        smudge = subprocess.run(["git-crypt", "smudge"], input=blob, capture_output=True, cwd=project, check=False)
        if smudge.returncode != 0:
            wrong.append(Finding(Mark.BAD, f"cannot decrypt {name}"))
    return tuple(wrong) or (Finding(Mark.OK, "every secret decrypts"),)


def main(argv: list[str]) -> int:
    """Check the project in the current folder; `--fix` puts `.gitattributes` right first."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    project = Path.cwd()
    try:
        if not in_scope(project):
            print(Finding(Mark.NOTE, "git-crypt is not set up for .00-secrets/: nothing to check"))
            return EXIT_SAFE
        findings: list[Finding] = []
        if "--fix" in argv:
            findings.append(fix_attributes(project))
        files = tracked_secrets(project)
        findings.extend(text_findings(project, files))
        findings.extend(decrypt_findings(project, files))
    except GitError as error:
        print(Finding(Mark.BAD, str(error)))
        return EXIT_UNSAFE
    for finding in findings:
        print(finding)
    return EXIT_UNSAFE if any(finding.mark is Mark.BAD for finding in findings) else EXIT_SAFE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
