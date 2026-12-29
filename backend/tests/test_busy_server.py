"""Many requests at once must wait their turn, not lock the server up."""
import asyncio

import httpx
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core import dep
from app.core.security import create_access_token, hash_password, password_fingerprint
from app.main import app
from app.models.user import User
from app.services.ai_engine import SIMILARITY_FULL_MATCH, calculate_match, calculate_semantic_score, clean_text, read_resume, recommend_jobs


@pytest.fixture
def headers(db):
    user = User(full_name="Busy Person", email="busy@example.com", password_hash=hash_password("Str0ngPass1"), role="candidate", is_active=True)
    db.add(user)
    db.commit()
    token = create_access_token({"user_id": user.id, "role": user.role, "pwv": password_fingerprint(user.password_hash)})
    db.close()  # leave every connection to the requests
    return {"Authorization": f"Bearer {token}"}


async def _ask(headers, times: int) -> list[httpx.Response]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers, timeout=60) as client:
        return await asyncio.gather(*(client.get("/jobs/") for _ in range(times)))


def test_more_requests_than_connections_and_threads_all_succeed(headers):
    async def run():
        async with asyncio.timeout(20):  # the lock-up lasted 30 seconds
            return await _ask(headers, 100)
    assert {r.status_code for r in asyncio.run(run())} == {200}


def test_a_full_server_says_so_and_recovers(headers, monkeypatch):
    monkeypatch.setattr(dep, "DB_WAIT_SECONDS", 0.05)
    monkeypatch.setattr(dep, "MAX_CONNECTIONS", 0)
    busy = asyncio.run(_ask(headers, 1))[0]
    assert busy.status_code == 503 and "very busy" in busy.json()["detail"] and busy.headers["retry-after"] == "10"
    monkeypatch.setattr(dep, "MAX_CONNECTIONS", 1)
    assert [r.status_code for r in asyncio.run(_ask(headers, 3))] == [200] * 3  # one place, handed on each time


def test_a_failed_request_gives_its_place_back(headers, monkeypatch):
    monkeypatch.setattr(dep, "DB_WAIT_SECONDS", 1)
    monkeypatch.setattr(dep, "MAX_CONNECTIONS", 1)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers) as client:
            return [(await client.get(path)).status_code for path in ("/jobs/999999", "/admin/top-candidates", "/jobs/")]
    assert asyncio.run(run()) == [404, 403, 200]


@pytest.mark.parametrize("job, cv", [
    ("Python developer building REST APIs with Docker", "Built REST APIs in Python. Python and Docker every day."),
    ("Support lead for a team of agents", "Accounts clerk, invoices and Excel"),
    ("Data analyst: SQL, SQL and more SQL", "SQL analyst. Data, data, data and dashboards"),
])
def test_text_score_is_the_tfidf_cosine_scikit_learn_gives(job, cv):
    matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True).fit_transform([clean_text(job), clean_text(cv)])
    expected = min(float(cosine_similarity(matrix[0], matrix[1])[0][0]) / SIMILARITY_FULL_MATCH, 1) * 100
    assert calculate_semantic_score(job, cv) == pytest.approx(expected, abs=0.006)


def test_text_score_of_empty_or_filler_text_is_zero():
    assert calculate_semantic_score("", "python") == calculate_semantic_score("the and of", "the and of") == 0


def test_reading_the_resume_once_gives_the_same_result_for_every_job():
    cv = "Backend developer 2018 - 2024. Python, FastAPI, Docker. Juggling."
    jobs = [{"id": i, "title": t, "description": d, "required_skills": s, "min_experience": 2}
            for i, (t, d, s) in enumerate([("Clown", "Circus work", "juggling"), ("Developer", "Python APIs", ""), ("Clerk", "Excel", "excel")])]
    facts = read_resume(cv)
    for job in jobs:
        args = {"required_skills": job["required_skills"], "min_experience": 2, "job_title": job["title"]}
        assert calculate_match(job["description"], facts, **args) == calculate_match(job["description"], cv, **args)
    assert "juggling" not in facts.skills  # one job's own skill must not leak into the next job's result
    assert {r["job_id"] for r in recommend_jobs(cv, jobs)} == {0, 1, 2}
