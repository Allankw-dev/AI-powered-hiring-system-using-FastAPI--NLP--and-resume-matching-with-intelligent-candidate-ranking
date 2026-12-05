"""Check that requirements.lock is a complete, pinned and hashed install of requirements.txt.

    python -m scripts.check_lock

Exit code 1 (with a plain explanation) when someone edited requirements.txt without re-locking, or the lock is incomplete.
This is a development and CI check: it needs the 'packaging' library, which the dev requirements already bring in.
"""
import re
import sys
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
FIX = (
    "Re-lock with:  pip-compile --generate-hashes --strip-extras -o requirements.lock requirements.txt\n"
    "(or run the 'Update dependency lock' workflow on GitHub and commit the file it produces)."
)


def _logical_lines(text: str) -> list[str]:
    """Join lines that end with a backslash and drop comments and blanks."""
    joined, current = [], ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.endswith("\\"):
            current += line[:-1] + " "
            continue
        current += line
        stripped = re.sub(r"(^|\s)#.*$", "", current).strip()
        if stripped:
            joined.append(stripped)
        current = ""
    return joined


def read_wanted(path: Path) -> dict[str, Requirement]:
    wanted = {}
    for line in _logical_lines(path.read_text(encoding="utf-8")):
        if line.startswith("-"):
            continue
        wanted[canonicalize_name(Requirement(line).name)] = Requirement(line)
    return wanted


def read_lock(path: Path) -> tuple[dict[str, tuple[str, int]], list[str]]:
    """({name: (version, number of hashes)}, lines that are not a plain 'name==version')."""
    locked, odd = {}, []
    for line in _logical_lines(path.read_text(encoding="utf-8")):
        hashes = len(re.findall(r"--hash=sha256:[0-9a-f]{64}", line))
        spec = re.sub(r"\s--hash=\S+", "", line).split(";")[0].strip()
        match = re.fullmatch(r"([A-Za-z0-9_.\-]+)==([A-Za-z0-9_.!+\-]+)", spec)
        if not match:
            odd.append(spec)
            continue
        locked[canonicalize_name(match.group(1))] = (match.group(2), hashes)
    return locked, odd


def problems(requirements: Path, lock: Path) -> list[str]:
    found = []
    try:
        wanted = read_wanted(requirements)
    except InvalidRequirement as exc:
        return [f"requirements.txt has a line pip cannot read: {exc}"]
    locked, odd = read_lock(lock)
    found += [f"requirements.lock has a line that is not 'name==version': {line}" for line in odd]
    for name, (version, hashes) in sorted(locked.items()):
        if hashes == 0:
            found.append(f"{name}=={version} has no hash in requirements.lock")
    for name, requirement in sorted(wanted.items()):
        if name not in locked:
            found.append(f"{name} is in requirements.txt but missing from requirements.lock")
        elif not requirement.specifier.contains(locked[name][0], prereleases=True):
            found.append(f"requirements.txt wants {requirement.name}{requirement.specifier} but requirements.lock pins {locked[name][0]}")
    return found


def main() -> int:
    issues = problems(ROOT / "requirements.txt", ROOT / "requirements.lock")
    if issues:
        print("requirements.lock is out of step with requirements.txt:")
        for issue in issues:
            print(f"  - {issue}")
        print(FIX)
        return 1
    print("OK: requirements.lock pins and hashes everything in requirements.txt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
