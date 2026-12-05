"""The dependency lock must stay in step with requirements.txt, and the checker must notice when it does not."""
from pathlib import Path

from scripts import check_lock

H = "--hash=sha256:" + "a" * 64


def _write(tmp_path, requirements: str, lock: str):
    (tmp_path / "requirements.txt").write_text(requirements)
    (tmp_path / "requirements.lock").write_text(lock)
    return tmp_path / "requirements.txt", tmp_path / "requirements.lock"


def test_the_real_lock_matches_requirements():
    root = Path(check_lock.ROOT)
    assert check_lock.problems(root / "requirements.txt", root / "requirements.lock") == []


def test_a_complete_lock_passes(tmp_path):
    req, lock = _write(tmp_path, "fastapi~=0.165  # comment\nsqlalchemy~=2.1\n",
                       f"# header\nfastapi==0.165.1 \\\n    {H} \\\n    {H}\n    # via x\nsqlalchemy==2.1.3 \\\n    {H}\nstarlette==1.0 \\\n    {H}\n")
    assert check_lock.problems(req, lock) == []


def test_a_package_missing_from_the_lock_is_reported(tmp_path):
    req, lock = _write(tmp_path, "fastapi~=0.165\nbleach~=6.4\n", f"fastapi==0.165.1 \\\n    {H}\n")
    assert check_lock.problems(req, lock) == ["bleach is in requirements.txt but missing from requirements.lock"]


def test_a_version_outside_the_wanted_range_is_reported(tmp_path):
    req, lock = _write(tmp_path, "fastapi~=0.166\n", f"fastapi==0.165.1 \\\n    {H}\n")
    assert "wants fastapi~=0.166 but requirements.lock pins 0.165.1" in check_lock.problems(req, lock)[0]


def test_unhashed_and_unpinned_entries_are_reported(tmp_path):
    req, lock = _write(tmp_path, "fastapi~=0.165\n", "fastapi==0.165.1\nrequests>=2\n")
    text = " ".join(check_lock.problems(req, lock))
    assert "fastapi==0.165.1 has no hash" in text and "requests>=2" in text


def test_the_known_bad_opentelemetry_release_cannot_be_locked():
    """FastAPI 0.165 breaks with opentelemetry-api 1.46.0 (every request fails with a 500). Keep the pin until FastAPI is fixed."""
    root = Path(check_lock.ROOT)
    wanted = check_lock.read_wanted(root / "requirements.txt")
    locked, _ = check_lock.read_lock(root / "requirements.lock")
    assert "opentelemetry-api" in wanted
    assert not wanted["opentelemetry-api"].specifier.contains("1.46.0")
    assert not wanted["opentelemetry-api"].specifier.contains("1.46.0") and locked["opentelemetry-api"][0] != "1.46.0"
