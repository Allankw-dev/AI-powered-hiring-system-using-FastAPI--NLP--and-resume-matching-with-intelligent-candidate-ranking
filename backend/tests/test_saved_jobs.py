"""Bookmarked jobs: private to each person, safe to repeat, exported and erased with the account."""
from app.models.saved_job import SavedJob
from tests.conftest import PASSWORD, make_user

JOB = {"title": "Data analyst", "company": "Kijani", "description": "Analyse sales data every week.", "required_skills": "sql", "min_experience": 1}


def _job(client, admin_headers):
    return client.post("/jobs/", json=JOB, headers=admin_headers).json()["id"]


def test_save_is_repeatable_and_can_be_undone(client, db, admin_headers, candidate_headers):
    job_id = _job(client, admin_headers)
    for _ in range(2):
        r = client.put(f"/jobs/{job_id}/save", headers=candidate_headers)
        assert r.status_code == 200 and r.json() == {"job_id": job_id, "saved": True}
    assert db.query(SavedJob).count() == 1
    assert client.get("/jobs/saved", headers=candidate_headers).json() == {"job_ids": [job_id]}
    assert client.delete(f"/jobs/{job_id}/save", headers=candidate_headers).json()["saved"] is False
    assert client.delete(f"/jobs/{job_id}/save", headers=candidate_headers).status_code == 200  # nothing to undo is fine
    assert client.get("/jobs/saved", headers=candidate_headers).json() == {"job_ids": []}


def test_saving_a_job_that_does_not_exist_is_a_404(client, candidate_headers):
    assert client.put("/jobs/999/save", headers=candidate_headers).status_code == 404


def test_saved_jobs_are_private(client, db, admin_headers, candidate_headers):
    client.put(f"/jobs/{_job(client, admin_headers)}/save", headers=candidate_headers)
    make_user(db, "other@example.com")
    token = client.post("/auth/login", json={"email": "other@example.com", "password": PASSWORD}).json()["access_token"]
    assert client.get("/jobs/saved", headers={"Authorization": f"Bearer {token}"}).json() == {"job_ids": []}


def test_deleting_a_job_removes_its_bookmarks(client, db, admin_headers, candidate_headers):
    job_id = _job(client, admin_headers)
    client.put(f"/jobs/{job_id}/save", headers=candidate_headers)
    assert client.delete(f"/jobs/{job_id}", headers=admin_headers).status_code == 200
    assert db.query(SavedJob).count() == 0


def test_saved_jobs_are_exported_and_erased_with_the_account(client, db, admin_headers, candidate_headers):
    job_id = _job(client, admin_headers)
    client.put(f"/jobs/{job_id}/save", headers=candidate_headers)
    assert client.get("/users/me/export", headers=candidate_headers).json()["saved_jobs"][0]["job_id"] == job_id
    assert client.request("DELETE", "/users/me", json={"password": PASSWORD}, headers=candidate_headers).status_code == 200
    assert db.query(SavedJob).count() == 0
