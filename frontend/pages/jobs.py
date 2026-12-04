import streamlit as st

import theme
from safe import esc_stored
from api import list_jobs, apply_to_job, my_resumes, my_applications, recommended_jobs, error_message


def _job_matches(job: dict, query: str) -> bool:
    haystack = " ".join(str(job.get(k) or "") for k in ("title", "company", "required_skills")).lower()
    return all(word in haystack for word in query.lower().split())


def render():
    if not st.session_state.get("token"):
        st.warning("Please log in first.")
        st.stop()

    if st.session_state.get("role") != "candidate":
        st.error("Access denied. Candidates only.")
        st.stop()

    # ── FETCH DATA ──
    response = list_jobs()
    if response.status_code != 200:
        st.error("Could not load jobs. Refresh the page to try again.")
        st.stop()

    jobs = response.json()
    theme.page_header("Open jobs", "Choose a resume and apply. Your application is scored against the job when you send it.", illustration="search")

    if not jobs:
        theme.empty_state("No jobs are open right now", "New jobs show up here as soon as a recruiter posts them. Check back soon.", "search")
        st.stop()

    resume_response = my_resumes()
    resumes = resume_response.json() if resume_response.status_code == 200 else []
    resume_options = {r["file_name"]: r["id"] for r in resumes}

    applied = set()
    apps_response = my_applications()
    if apps_response.status_code == 200:
        applied = {(a["job_id"], a["resume_id"]) for a in apps_response.json()}

    if not resumes:
        st.info("You need a resume before you can apply.")
        if st.button("Upload resume", key="jobs_upload", type="primary"):
            st.session_state.page = "Upload Resume"
            st.rerun()

    # Jobs that fit the newest resume best come first, each with a Match score (jobs already applied for with it have none).
    fit = {}
    if resumes:
        rec_response = recommended_jobs(limit=10)
        if rec_response.status_code == 200:
            fit = {r["job_id"]: r.get("match_score") for r in rec_response.json().get("recommendations", [])}

    if "jobs_prefill" in st.session_state:  # set by "See this job" on the dashboard
        st.session_state["jobs_query"] = st.session_state.pop("jobs_prefill")
    query = st.text_input("Search jobs", placeholder="Job title, company or skill", key="jobs_query")
    shown = [j for j in jobs if _job_matches(j, query)] if query.strip() else jobs
    shown = sorted(shown, key=lambda j: -(fit.get(j["id"]) if fit.get(j["id"]) is not None else -1))
    st.caption(f"Showing {len(shown)} of {theme.plural(len(jobs), 'job')}." + (" Best fit for your newest resume first." if fit else ""))

    if not shown:
        theme.empty_state("No jobs match your search", "Try a shorter search, or clear the box to see every open job.", "search")

    for job in shown:
        job_id = job["id"]
        skills = [s.strip() for s in (job.get("required_skills") or "").split(",") if s.strip()]
        years = job.get("min_experience", 0) or 0
        experience = f"{years:g} {'year' if years == 1 else 'years'} of experience or more" if years else "No minimum experience"

        with st.container(key=f"jobcard_{job_id}"):
            st.markdown(
                f'<div class="ah-card-head">{theme.tile(job.get("company") or job["title"])}'
                f'<div class="grow"><div class="ah-row-title" style="font-size:1.3rem">{esc_stored(job["title"])}</div>'
                f'<div class="ah-meta"><span>{esc_stored(job.get("company", "Company not given"))}</span><span>{experience}</span></div></div>'
                + (theme.match_chip(fit[job_id]) if fit.get(job_id) is not None else "")
                + "</div>"
                + theme.skill_chips(skills),
                unsafe_allow_html=True,
            )
            with st.expander("Read the full description"):
                st.markdown(f'<div class="ah-desc">{esc_stored(job.get("description", "No description provided."))}</div>', unsafe_allow_html=True)

            if not resumes:
                continue

            free = {name: rid for name, rid in resume_options.items() if (job_id, rid) not in applied}
            if not free:
                st.markdown('<span class="ah-chip"><i></i>You applied with all your resumes</span>', unsafe_allow_html=True)
                continue

            pick, act = st.columns([3, 1.3], vertical_alignment="bottom")
            with pick:
                selected_resume = st.selectbox("Resume to send", list(free.keys()), key=f"resume_{job_id}")
            with act:
                clicked = st.button("Apply", key=f"apply_{job_id}", type="primary", use_container_width=True)
            if clicked:
                apply_response = apply_to_job(job_id, free[selected_resume])
                if apply_response.status_code in [200, 201]:
                    score = apply_response.json().get("overall_score")
                    st.session_state["toast"] = f"Application sent. Your score for this job is {theme.show(score)} out of 100."
                    st.rerun()
                else:
                    st.error(error_message(apply_response, "Application failed."))
