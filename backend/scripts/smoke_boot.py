"""Start the real server and make real requests, so a broken dependency is caught before it reaches a deploy.

    python -m scripts.smoke_boot

It uses a throw-away SQLite database and a random free port, and never touches your .env or real data.
(A broken release of a library once made every request fail with a 500 even though the server started fine, so this
checks answers, not just startup.)
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _call(url: str, data: dict | None = None) -> tuple[int, str]:
    if not url.startswith("http://127.0.0.1:"):  # this script only ever talks to the server it started itself
        raise ValueError(f"refusing to call {url}")
    request = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                     headers={"Content-Type": "application/json"} if data is not None else {})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # nosec B310 - the scheme and host are checked above
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def main() -> int:
    port, tmp = _free_port(), Path(tempfile.mkdtemp())
    env = {
        **os.environ,
        "ENVIRONMENT": "development",
        "DATABASE_URL": f"sqlite:///{(tmp / 'smoke.db').as_posix()}",
        "SECRET_KEY": "smoke-test-key-" + "x" * 40,
        "OTP_DELIVERY": "log",
        "UPLOAD_DIR": str(tmp / "uploads"),
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    base, failures = f"http://127.0.0.1:{port}", []
    try:
        for _ in range(60):
            try:
                _call(base + "/health")
                break  # any answer, even an error, means the server is up; the checks below judge the answer
            except OSError:
                time.sleep(0.5)
        else:
            failures.append("the server did not start answering within 30 seconds")

        if not failures:
            status, body = _call(base + "/health")
            if status != 200 or '"ok"' not in body:
                failures.append(f"/health answered {status}: {body[:120]}")
            status, _ = _call(base + "/auth/login", {"email": "nobody@example.com", "password": "Wrong-Pass-1"})
            if status != 401:
                failures.append(f"a login with wrong details should answer 401 but answered {status}")
            status, _ = _call(base + "/jobs/")
            if status not in (401, 403):
                failures.append(f"/jobs/ without a login should answer 401 or 403 but answered {status}")
    finally:
        server.terminate()
        try:
            output, _ = server.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            output, _ = server.communicate()

    if failures:
        print("SMOKE TEST FAILED:")
        for failure in failures:
            print(f"  - {failure}")
        print("--- last server output ---")
        print("\n".join((output or "").splitlines()[-25:]))
        return 1
    print("OK: the server started and answered /health, a bad login and a protected route correctly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
