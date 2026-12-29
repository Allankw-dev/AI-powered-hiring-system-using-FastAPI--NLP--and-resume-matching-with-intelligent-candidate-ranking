"""One job: what it is, how your resume fits, and applying. Has its own address (/job?id=12) that can be shared."""
import streamlit as st

import job_filters
import router
import theme
from api import apply_to_job, error_message, get_job, my_applications, my_resumes, recommended_jobs, saved_jobs
from views.jobs import experience_text, save_button
from safe import esc_stored


def _json(response, default):
    return response.json() if response.status_code == 200 else default


@st.dialog("Application sent")
def _score_reveal(result: dict, job_title: str):
    """The score, put together part by part in front of the person it is about."""
    found, missing = result.get("matched_skills") or [], result.get("missing_skills") or []
    theme.html(
        '<div class="ah-reveal">'
        f'<p class="ah-note">Your score for {esc_stored(job_title)}</p>'
        f'<div class="ah-score ah-total">{theme.counting(result.get("overall_score"))}<small>/100</small></div>'
        f'<div style="margin-top:1rem">{theme.score_bar(result, tall=True)}</div>'
        f'{theme.gauges(result, points=True)}'
        '<div class="after">'
        + (f'<div style="margin-top:1.1rem"><b>Skills found in your resume</b>{theme.skill_chips(found, have=True)}</div>' if found else "")
        + (f'<div style="margin-top:.6rem"><b>Asked for, not found</b>{theme.skill_chips(missing, missing=True)}</div>' if missing else "")
        + '<p class="ah-note" style="margin-top:.9rem">The score only sorts applications. A person reads yours and decides.</p></div></div>'
    )
    with st.container(horizontal=True):
        if st.button("See my applications", key="reveal_apps", type="primary"):
            router.go("Applications")
        if st.button("Keep looking", key="reveal_jobs"):
            router.go("Jobs")


def _fit(resume_id: int, job_id: int):
    recs = _json(recommended_jobs(resume_id=resume_id, limit=200), {}).get("recommendations", [])
    return next((r for r in recs if r["job_id"] == job_id), None)


def _apply_panel(job: dict):
    job_id = job["id"]
    resumes = _json(my_resumes(), [])
    if not resumes:
        theme.html('<div class="ah-row-title">Apply for this job</div><p class="ah-note">Your resume is what gets scored and sent, so upload it first.</p>')
        if st.button("Upload resume", key="job_upload", type="primary", width="stretch"):
            router.go("Upload Resume")
        return

    sent = {a["resume_id"]: a for a in _json(my_applications(), []) if a["job_id"] == job_id}
    names = {r["id"]: r["file_name"] for r in resumes}
    free = [rid for rid in names if rid not in sent]

    if sent:
        latest = next(iter(sent.values()))
        theme.html(
            f'<div class="ah-card-head"><div class="grow ah-row-title">You applied</div>{theme.status_chip(latest.get("status"))}</div>'
            f'<div class="ah-score-line"><span class="ah-score">{theme.show(latest.get("overall_score"))}<small>/100</small></span>{theme.score_bar(latest)}</div>'
        )
        if st.button("See my applications", key="job_apps", width="stretch"):
            router.go("Applications")
        if not free:
            return
        theme.html('<div class="ah-row-title" style="margin-top:.5rem">Apply with another resume</div>')
    else:
        theme.html('<div class="ah-row-title">Apply for this job</div>')

    resume_id = st.selectbox("Resume to send", free, format_func=names.get, key=f"apply_with_{job_id}")
    fit = _fit(resume_id, job_id)
    if fit:
        theme.html(
            theme.match_chip(fit.get("match_score"))
            + (f'<div style="margin-top:.8rem"><b>In your resume</b>{theme.skill_chips(fit.get("matched_skills"), have=True)}</div>' if fit.get("matched_skills") else "")
            + (f'<div style="margin-top:.4rem"><b>Asked for, not found</b>{theme.skill_chips(fit.get("missing_skills"), missing=True)}</div>' if fit.get("missing_skills") else "")
        )
    if st.button("Apply", key=f"apply_{job_id}", type="primary", width="stretch"):
        with st.spinner("Sending your application..."):
            response = apply_to_job(job_id, resume_id)
        if response.status_code in (200, 201):
            st.session_state["score_reveal"] = (response.json(), job["title"])
            st.rerun()
        st.error(error_message(response, "Could not send your application."))


def render():
    job_id = st.query_params.get("id", "")
    response = get_job(int(job_id)) if job_id.isdecimal() and len(job_id) < 10 else None
    if st.button("All jobs", key="job_back", type="tertiary", icon=":material/arrow_back:"):
        router.go("Jobs")
    if response is None or response.status_code == 404:
        theme.empty_state("This job is no longer open", "It may have been closed, or the link is incomplete.", "search")
        return
    if response.status_code != 200:
        st.error(error_message(response, "Could not load this job. Refresh the page to try again."))
        return

    job = response.json()
    if "score_reveal" in st.session_state:
        _score_reveal(*st.session_state.pop("score_reveal"))

    left, right = st.columns([1.9, 1], gap="large")
    with left:
        theme.html(
            f'<div class="ah-head"><h1>{esc_stored(job["title"])}</h1>'
            f'<p>{esc_stored(job.get("company", "Company not given"))}, {experience_text(job).lower()}</p></div>'
        )
        save_button(job["id"], job["id"] in _json(saved_jobs(), {}).get("job_ids", []))
        skills = job_filters.skills_of(job)
        if skills:
            theme.section_title("Skills asked for")
            theme.html(theme.skill_chips(skills))
        theme.section_title("About the job")
        theme.html(f'<div class="ah-desc">{esc_stored(job.get("description", "No description provided."))}</div>')
    with right:
        with st.container(key="panel_apply"):
            _apply_panel(job)
