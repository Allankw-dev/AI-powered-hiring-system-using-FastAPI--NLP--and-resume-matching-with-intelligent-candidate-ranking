import streamlit as st

import router
import theme
from api import get_my_profile, list_jobs, my_applications, my_resumes, recommended_jobs, saved_jobs
from safe import plain


def _json(response, default):
    return response.json() if response.status_code == 200 else default


def _job_line(job_id: int, title: str, company: str, chip: str = "", *, where: str):
    """A one-line job that opens its page."""
    with st.container(key=f"mine_{where}_{job_id}", horizontal=True, vertical_alignment="center", gap="small"):
        with st.container(gap=None):
            with st.container(key=f"joblink_{where}_{job_id}"):
                st.page_link(router.page("Job"), label=theme.label(title), query_params={"id": str(job_id)})
            theme.html(f'<div class="ah-row-sub">{theme.esc_stored(company)}</div>')
        if chip:
            theme.html(chip)


def render():
    applications = my_applications()
    resumes = _json(my_resumes(), [])
    apps = _json(applications, [])
    jobs = _json(list_jobs(), [])
    jobs_by_id = {j["id"]: j for j in jobs}

    names = plain(_json(get_my_profile(), {}).get("full_name") or "").split()
    theme.page_header(
        f"Hello, {names[0]}" if names else "Dashboard",
        f"You have uploaded {theme.plural(len(resumes), 'resume')} and sent {theme.plural(len(apps), 'application')}. "
        f"{theme.plural(len(jobs), 'job')} {'is' if len(jobs) == 1 else 'are'} open.",
    )

    answered = sum(1 for a in apps if str(a.get("status", "")).lower() in ("shortlisted", "rejected"))
    if not (resumes and apps and answered):  # the three steps have done their job once all are complete
        theme.html(theme.journey(len(resumes), len(apps), answered))

    if applications.status_code != 200:
        st.error("Could not load your applications. Refresh the page to try again.")
        return
    if not resumes:
        theme.empty_state("Start with your resume", "Every application is scored against the job using your resume, so upload it before you apply.", "sheet")
        if st.button("Upload resume", key="dash_upload", type="primary"):
            router.go("Upload Resume")
        return

    main, side = st.columns([1.7, 1], gap="large")
    with main:
        if apps:
            theme.section_title("Your latest applications")
            theme.html(theme.cards([theme.application_row(a, jobs_by_id.get(a.get("job_id"))) for a in apps[:4]]))
            theme.html(theme.score_key())
        else:
            theme.empty_state("Find a job to apply for", "Pick an open job and choose which resume to send. You will see your score for it straight away.", "search")
        with st.container(horizontal=True):
            if st.button("Browse jobs", key="dash_browse", type="primary"):
                router.go("Jobs")
            if apps and st.button("See all applications", key="dash_all"):
                router.go("Applications")

    with side:
        matches = [m for m in _json(recommended_jobs(limit=3), {}).get("recommendations", []) if (m.get("match_score") or 0) >= 1]
        if matches:
            theme.section_title("Closest matches", "Open jobs you have not applied to, compared with your newest resume.")
            for m in matches:
                _job_line(m["job_id"], m.get("job_title", ""), m.get("company", ""), theme.match_chip(m.get("match_score")), where="rec")
        saved = [jobs_by_id[i] for i in _json(saved_jobs(), {}).get("job_ids", []) if i in jobs_by_id]
        if saved:
            theme.section_title("Saved jobs")
            for job in saved[:4]:
                _job_line(job["id"], job["title"], job.get("company", ""), where="saved")
