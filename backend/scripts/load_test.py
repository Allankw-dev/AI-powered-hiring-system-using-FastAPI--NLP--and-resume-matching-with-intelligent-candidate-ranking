"""See how the API copes when many people use it at once.

    python -m scripts.load_test
    python -m scripts.load_test --people 25 200 --seconds 30

It starts its own server on this computer with a throw-away SQLite database full of made-up people and jobs, and
never touches your .env, your real data or the live site. Each simulated person signs in, then does something every
1 to 3 seconds: browse jobs, open one, get recommendations, save a job, apply. One recruiter keeps opening the ranked list.

Exit code 1 means a request failed, or the slowest 5% took longer than --max-ms. The numbers describe this computer
and SQLite: use them to compare before and after a change, not to predict what a small hosted server can carry.
"""
import argparse
import hashlib
import http.client
import json
import os
import random
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"  # fixed on purpose: this script must never be pointed at a live site
PASSWORD = secrets.token_urlsafe(16)  # a new one for the made-up accounts of every run
JOB_COUNT = 200
PAUSE = (1.0, 3.0)  # seconds between two clicks of one person; keeps each account below its own rate limit


def isolated_env(tmp: Path) -> dict:
    """Settings that win over .env, so no real database, mailbox or AI account can be reached."""
    return {
        "ENVIRONMENT": "development", "DATABASE_URL": f"sqlite:///{(tmp / 'load.db').as_posix()}",
        "SECRET_KEY": "load-test-key-" + "x" * 40, "FRONTEND_PROXY_KEY": "load-test-proxy-" + "x" * 40,
        "UPLOAD_DIR": str(tmp / "uploads"), "OTP_DELIVERY": "log", "RESEND_API_KEY": "", "ADMIN_EMAIL": "",
        "ADMIN_EMAIL_PASSWORD": "", "ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": "", "ALLOWED_HOSTS": "",
    }


def seed(people: int) -> tuple[list[int], str]:
    """Made-up jobs, candidates and resumes. Returns the job ids and a recruiter's token (recruiters need a 2FA code to sign in)."""
    from app.core.database import Base, SessionLocal, engine
    from app.core.security import create_access_token, hash_password, password_fingerprint
    from app.models import Job, Resume, User
    from app.services.ai_engine import estimate_experience, extract_skills
    from scripts.seed_demo import CANDIDATES, JOBS

    Base.metadata.create_all(bind=engine)
    password_hash = hash_password(PASSWORD)
    with SessionLocal() as db:
        admin = User(full_name="Load Recruiter", email="recruiter@example.com", password_hash=password_hash, role="admin", is_active=True)
        users = [User(full_name=f"Load Person {i}", email=f"person{i}@example.com", password_hash=password_hash,
                      role="candidate", is_active=True) for i in range(people)]
        db.add_all([admin, *users])
        db.flush()
        jobs = []
        for i in range(JOB_COUNT):
            title, company, years, description, skills = JOBS[i % len(JOBS)]
            jobs.append(Job(title=f"{title} {i}", company=company, min_experience=years, description=description,
                            required_skills=skills, created_by=admin.id))
        db.add_all(jobs)
        for i, user in enumerate(users):
            text = CANDIDATES[i % len(CANDIDATES)][2]
            db.add(Resume(user_id=user.id, file_name="cv.txt", file_path="load/none", checksum=hashlib.sha256(f"{i}{text}".encode()).hexdigest(),
                          parsed_text=text, extracted_skills=json.dumps(extract_skills(text)),
                          experience_years=estimate_experience(text), verification_status="verified"))
        db.commit()
        token = create_access_token({"user_id": admin.id, "role": "admin", "pwv": password_fingerprint(admin.password_hash)})
        job_ids = [job.id for job in jobs]
    engine.dispose()
    return job_ids, token


class Results:
    def __init__(self):
        self._lock = threading.Lock()
        self.times: dict[str, list[float]] = defaultdict(list)
        self.failures: Counter = Counter()

    def add(self, name: str, ms: float, problem: str | None) -> None:
        with self._lock:
            self.times[name].append(ms)
            if problem:
                self.failures[f"{name}: {problem}"] += 1


class Person:
    """One visitor with their own connection, address and login."""

    def __init__(self, port: int, results: Results, number: int, token: str = ""):
        self.connection = http.client.HTTPConnection(HOST, port, timeout=30)
        self.results, self.number, self.token = results, number, token

    def call(self, name: str, method: str, path: str, body: dict | None = None):
        headers = {"Content-Type": "application/json", "X-Frontend-Key": os.environ["FRONTEND_PROXY_KEY"],
                   "X-Visitor-IP": f"10.0.{self.number // 250}.{self.number % 250 + 1}"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        started, data, problem = time.perf_counter(), None, None
        try:
            self.connection.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = self.connection.getresponse()
            raw = response.read()
            if response.status == 200:
                data = json.loads(raw)
            else:
                problem = f"answered {response.status}"
        except (OSError, http.client.HTTPException, ValueError) as exc:
            problem = type(exc).__name__
            self.connection.close()  # the next call reconnects
        self.results.add(name, (time.perf_counter() - started) * 1000, problem)
        return data


def candidate(person: Person, job_ids: list[int], first_job: int, stop: threading.Event, start_after: float) -> None:
    if stop.wait(start_after):
        return
    login = person.call("sign in", "POST", "/auth/login", {"email": f"person{person.number}@example.com", "password": PASSWORD})
    if not login:
        return
    person.token = login["access_token"]
    resume_id = person.call("own resumes", "GET", "/resumes/my")
    resume_id = resume_id[0]["id"] if resume_id else None
    to_apply = iter(job_ids[first_job:first_job + 20])
    while not stop.wait(random.uniform(*PAUSE)):
        job, action = random.choice(job_ids), random.choices(
            ["list", "open", "recommend", "saved", "save", "mine", "apply"], [30, 25, 10, 10, 10, 10, 5])[0]
        if action == "list":
            person.call("browse jobs", "GET", "/jobs/")
        elif action == "open":
            person.call("open a job", "GET", f"/jobs/{job}")
        elif action == "recommend":
            person.call("recommendations", "GET", "/jobs/recommended")
        elif action == "saved":
            person.call("saved jobs", "GET", "/jobs/saved")
        elif action == "save":
            person.call("save a job", "PUT", f"/jobs/{job}/save")
        elif action == "mine":
            person.call("own applications", "GET", "/applications/my")
        elif resume_id and (target := next(to_apply, None)):
            person.call("apply", "POST", "/applications/", {"job_id": target, "resume_id": resume_id})


def recruiter(person: Person, stop: threading.Event) -> None:
    while not stop.wait(3):
        person.call("ranked list", "GET", "/admin/top-candidates?limit=100")


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * share))]


def run_stage(port: int, people: int, seconds: int, job_ids: list[int], admin_token: str, stage: int) -> tuple[Results, float]:
    results, stop = Results(), threading.Event()
    ramp = min(5.0, seconds / 3)  # people arrive over a few seconds, not in the same instant
    first_job = stage * 20 % JOB_COUNT  # a new slice each stage: nobody can apply twice for one job
    threads = [threading.Thread(target=candidate, daemon=True, args=(Person(port, results, i), job_ids, first_job, stop, ramp * i / people))
               for i in range(people)]
    threads.append(threading.Thread(target=recruiter, daemon=True, args=(Person(port, results, people, admin_token), stop)))
    started = time.perf_counter()
    for thread in threads:
        thread.start()
    time.sleep(seconds)
    stop.set()
    for thread in threads:
        thread.join(timeout=35)
    return results, time.perf_counter() - started


def report(people: int, results: Results, took: float, max_ms: int) -> bool:
    everything = [ms for times in results.times.values() for ms in times]
    failed, slow = sum(results.failures.values()), percentile(everything, 0.95)
    passed = not failed and slow <= max_ms
    print(f"\n{people} people at once: {'OK' if passed else 'PROBLEM'}  ({len(everything)} requests, "
          f"{len(everything) / took:.0f} per second, {failed} failed)")
    print(f"  {'':<18}{'requests':>9}{'typical':>10}{'slowest 5%':>12}{'worst':>10}")
    for name, times in [("everything", everything), *sorted(results.times.items(), key=lambda item: -percentile(item[1], 0.95))]:
        print(f"  {name:<18}{len(times):>9}{percentile(times, 0.5):>7.0f} ms{percentile(times, 0.95):>9.0f} ms{max(times):>7.0f} ms")
    for problem, count in results.failures.most_common(5):
        print(f"  FAILED {count}x  {problem}")
    return passed


def wait_until_up(port: int, server: subprocess.Popen) -> bool:
    for _ in range(80):
        if server.poll() is not None:
            return False
        try:
            with socket.create_connection((HOST, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Load test against a private server on this computer.")
    parser.add_argument("--people", type=int, nargs="+", default=[10, 50, 100], help="how many at once; several numbers run one after another")
    parser.add_argument("--seconds", type=int, default=15, help="length of each round")
    parser.add_argument("--max-ms", type=int, default=2000, help="the slowest 5%% may take at most this long")
    args = parser.parse_args()
    if not all(1 <= n <= 500 for n in args.people) or not 5 <= args.seconds <= 600 or len(args.people) > 10:
        parser.error("use 1 to 500 people, 5 to 600 seconds and at most 10 rounds")

    tmp = Path(tempfile.mkdtemp(prefix="hiring-load-"))
    os.environ.update(isolated_env(tmp))  # before anything from app is imported
    log_path, server = tmp / "server.log", None
    try:
        print("Preparing made-up people and jobs...")
        job_ids, admin_token = seed(max(args.people))
        with socket.socket() as s:
            s.bind((HOST, 0))
            port = s.getsockname()[1]
        with log_path.open("w", encoding="utf-8") as log:  # a file, not a pipe: a full pipe would freeze the server
            server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(port), "--no-access-log"],
                                      cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        if not wait_until_up(port, server):
            print("LOAD TEST FAILED: the server did not start.\n" + log_path.read_text(encoding="utf-8", errors="replace")[-2000:])
            return 1
        passed = True
        for stage, people in enumerate(args.people):
            passed = report(people, *run_stage(port, people, args.seconds, job_ids, admin_token, stage), args.max_ms) and passed
        if not passed:
            errors = [line for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines() if "Error" in line]
            for line, count in Counter(errors).most_common(5):
                print(f"  server log {count}x  {line[:200]}")
        print("\n" + ("OK: every round stayed fast and nothing failed." if passed else "LOAD TEST FAILED: see the rounds marked PROBLEM."))
        return 0 if passed else 1
    finally:
        if server and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
