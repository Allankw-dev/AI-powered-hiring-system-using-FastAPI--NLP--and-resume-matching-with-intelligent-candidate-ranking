"""Job recommendations, withdrawing, the application timeline, recruiter notes and tags."""
from tests.conftest import PASSWORD, make_user
from tests.test_hiring_flow import CV, create_job, upload_txt


def second_candidate(client, db, email="two@example.com"):
    make_user(db, email)
    token = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def apply(client, headers, job_id, resume_id):
    r = client.post("/applications/", json={"job_id": job_id, "resume_id": resume_id}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# ── job recommendations ──
def test_recommendations_rank_jobs_and_skip_applied_ones(client, admin_headers, candidate_headers):
    fit = create_job(client, admin_headers, title="Backend Engineer")
    poor = create_job(client, admin_headers, title="Pastry Chef", company="Bakery",
                      description="Bake bread and pastries every morning for our busy shop customers.",
                      required_skills="baking, pastry", min_experience=0)
    rid = upload_txt(client, candidate_headers).json()["id"]

    body = client.get("/jobs/recommended", headers=candidate_headers).json()
    assert body["resume_id"] == rid
    recs = body["recommendations"]
    assert [r["job_id"] for r in recs] == [fit["id"], poor["id"]]
    assert recs[0]["match_score"] > recs[1]["match_score"]
    assert "python" in recs[0]["matched_skills"] and "kubernetes" in recs[0]["missing_skills"]

    apply(client, candidate_headers, fit["id"], rid)
    again = client.get(f"/jobs/recommended?resume_id={rid}", headers=candidate_headers).json()["recommendations"]
    assert [r["job_id"] for r in again] == [poor["id"]]  # already applied for: not suggested again
    assert len(client.get("/jobs/recommended?limit=1", headers=candidate_headers).json()["recommendations"]) <= 1


def test_recommendations_need_login_and_a_resume_of_your_own(client, db, admin_headers, candidate_headers):
    assert client.get("/jobs/recommended").status_code in (401, 403)
    assert client.get("/jobs/recommended", headers=candidate_headers).json() == {"resume_id": None, "recommendations": []}
    create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    other = second_candidate(client, db)
    assert client.get(f"/jobs/recommended?resume_id={rid}", headers=other).status_code == 404  # not their resume
    assert client.get("/jobs/recommended?limit=0", headers=candidate_headers).status_code == 422
    assert client.get("/jobs/recommended?limit=201", headers=candidate_headers).status_code == 422


# ── timeline and withdrawing ──
def test_timeline_follows_the_application(client, admin_headers, candidate_headers):
    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    app_id = apply(client, candidate_headers, job["id"], rid)["application_id"]

    first = client.get("/applications/my", headers=candidate_headers).json()[0]
    assert [s["kind"] for s in first["timeline"]] == ["submitted"]

    assert client.post(f"/admin/applications/{app_id}/shortlist", headers=admin_headers).status_code == 200
    steps = client.get("/applications/my", headers=candidate_headers).json()[0]["timeline"]
    assert [s["kind"] for s in steps] == ["submitted", "shortlisted"]
    assert all(s["at"] for s in steps)


def test_withdraw_removes_the_candidate_from_the_ranking(client, db, admin_headers, candidate_headers):
    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    first = apply(client, candidate_headers, job["id"], rid)
    other = second_candidate(client, db)
    rid2 = upload_txt(client, other, text="Graphic designer. Photoshop, Illustrator, branding. " * 12).json()["id"]
    apply(client, other, job["id"], rid2)

    assert client.post(f"/applications/{first['application_id']}/withdraw", headers=candidate_headers).json()["status"] == "withdrawn"
    top = client.get("/admin/top-candidates", headers=admin_headers).json()
    by_email = {t["applicant_email"]: t for t in top}
    assert by_email["cand@example.com"]["status"] == "withdrawn" and by_email["cand@example.com"]["ranking_position"] is None
    assert by_email["two@example.com"]["ranking_position"] == 1  # the gap closed
    steps = client.get("/applications/my", headers=candidate_headers).json()[0]["timeline"]
    assert [s["kind"] for s in steps] == ["submitted", "withdrawn"]


def test_withdraw_rules(client, db, admin_headers, candidate_headers):
    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    app_id = apply(client, candidate_headers, job["id"], rid)["application_id"]
    stranger = second_candidate(client, db)
    assert client.post(f"/applications/{app_id}/withdraw", headers=stranger).status_code == 404  # not theirs
    assert client.post(f"/applications/{app_id}/withdraw").status_code in (401, 403)

    assert client.post(f"/applications/{app_id}/withdraw", headers=candidate_headers).status_code == 200
    assert client.post(f"/applications/{app_id}/withdraw", headers=candidate_headers).status_code == 400  # twice
    assert client.post(f"/admin/applications/{app_id}/shortlist", headers=admin_headers).status_code == 400  # cannot decide on it

    job2 = create_job(client, admin_headers, title="Other role")
    app2 = apply(client, candidate_headers, job2["id"], rid)["application_id"]
    client.post(f"/admin/applications/{app2}/reject", headers=admin_headers)
    assert client.post(f"/applications/{app2}/withdraw", headers=candidate_headers).status_code == 400  # already closed

    job3 = create_job(client, admin_headers, title="Third role")
    app3 = apply(client, candidate_headers, job3["id"], rid)["application_id"]
    client.post(f"/admin/applications/{app3}/shortlist", headers=admin_headers)
    assert client.post(f"/applications/{app3}/withdraw", headers=candidate_headers).status_code == 200  # a shortlisted person may decline


# ── recruiter notes and tags ──
def test_notes_are_admin_only_and_clean(client, admin_headers, candidate_headers):
    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    app_id = apply(client, candidate_headers, job["id"], rid)["application_id"]

    assert client.get(f"/admin/applications/{app_id}/notes", headers=candidate_headers).status_code == 403
    assert client.post(f"/admin/applications/{app_id}/notes", json={"note": "x"}, headers=candidate_headers).status_code == 403

    r = client.post(f"/admin/applications/{app_id}/notes", headers=admin_headers,
                    json={"note": "Strong on APIs.\nAsk about Kubernetes.", "tags": "Call back, strong ,call back, "})
    assert r.status_code == 201, r.text
    note = r.json()
    assert note["tags"] == ["Call back", "strong"] and note["mine"] is True  # trimmed and de-duplicated

    assert client.get(f"/admin/applications/{app_id}/notes", headers=admin_headers).json()[0]["note"].startswith("Strong on APIs")
    top = client.get("/admin/top-candidates", headers=admin_headers).json()[0]
    assert top["notes_count"] == 1 and top["tags"] == ["Call back", "strong"]

    assert client.delete(f"/admin/notes/{note['id']}", headers=candidate_headers).status_code == 403
    assert client.delete(f"/admin/notes/{note['id']}", headers=admin_headers).status_code == 200
    assert client.get(f"/admin/applications/{app_id}/notes", headers=admin_headers).json() == []
    assert client.delete(f"/admin/notes/{note['id']}", headers=admin_headers).status_code == 404


def test_note_validation(client, admin_headers, candidate_headers):
    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    app_id = apply(client, candidate_headers, job["id"], rid)["application_id"]
    url = f"/admin/applications/{app_id}/notes"
    assert client.post(url, json={"note": ""}, headers=admin_headers).status_code == 422
    assert client.post(url, json={"note": "x" * 1001}, headers=admin_headers).status_code == 422
    assert client.post(url, json={"note": "ok", "tags": "a,b,c,d,e,f"}, headers=admin_headers).status_code == 422
    assert client.post("/admin/applications/9999/notes", json={"note": "ok"}, headers=admin_headers).status_code == 404
    long_tag = client.post(url, json={"note": "ok", "tags": "t" * 60}, headers=admin_headers).json()
    assert long_tag["tags"] == ["t" * 24]


# ── privacy: the new data is exported and erased with the account ──
def test_export_and_delete_cover_timeline_and_notes(client, db, admin_headers, candidate_headers):
    from app.models.applicant_note import ApplicantNote
    from app.models.application_event import ApplicationEvent

    job = create_job(client, admin_headers)
    rid = upload_txt(client, candidate_headers).json()["id"]
    app_id = apply(client, candidate_headers, job["id"], rid)["application_id"]
    client.post(f"/admin/applications/{app_id}/shortlist", headers=admin_headers)
    client.post(f"/admin/applications/{app_id}/notes", json={"note": "Good fit", "tags": "keen"}, headers=admin_headers)

    data = client.get("/users/me/export", headers=candidate_headers).json()
    assert [e["step"] for e in data["application_timeline"]] == ["submitted", "shortlisted"]
    assert data["recruiter_notes_about_you"][0]["note"] == "Good fit"

    r = client.request("DELETE", "/users/me", json={"password": PASSWORD}, headers=candidate_headers)
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.query(ApplicationEvent).count() == 0 and db.query(ApplicantNote).count() == 0


# ── matching understands everyday (non-technical) skills and their usual wordings ──
def test_everyday_skills_and_alternative_wordings_match():
    from app.services.ai_engine import extract_skills, parse_required_skills

    found = extract_skills("Customer care agent. Bookkeeping in QuickBooks and MS Excel. Fluent Kiswahili. Handled stock control and logistics.")
    for expected in ("customer service", "accounting", "quickbooks", "excel", "swahili", "inventory management", "supply chain"):
        assert expected in found, expected
    # the recruiter may type it either way; both end up as the same skill
    assert parse_required_skills("Customer Care, Bookkeeping; Kiswahili") == ["customer service", "accounting", "swahili"]


def test_a_non_technical_job_scores_a_matching_resume_higher(client, admin_headers, candidate_headers):
    job = create_job(client, admin_headers, title="Accounts Assistant", company="Kijani Foods",
                     description="Record invoices and payments, reconcile accounts and prepare monthly reports for the finance team.",
                     required_skills="bookkeeping, customer care, quickbooks", min_experience=1)
    rid = upload_txt(client, candidate_headers, text=("Accounts clerk 2021 - 2024. Bookkeeping in QuickBooks, customer care for suppliers, "
                                                      "reconciliation and monthly reports. Contact: cand@example.com +254 712 345 678. ") * 4).json()["id"]
    result = apply(client, candidate_headers, job["id"], rid)
    assert result["skills_score"] == 100.0
