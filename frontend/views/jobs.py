import streamlit as st

import job_filters
import router
import theme
from api import error_message, list_jobs, my_applications, my_resumes, recommended_jobs, saved_jobs, set_job_saved
from safe import esc_stored

PAGE_SIZE = 15
YEARS = {"Any": None, "None needed": 0, "Up to 1 year": 1, "Up to 3 years": 3, "Up to 5 years": 5}


def _json(response, default):
    return response.json() if response.status_code == 200 else default


def experience_text(job: dict) -> str:
    years = job.get("min_experience", 0) or 0
    return f"{years:g} {'year' if years == 1 else 'years'} of experience or more" if years else "No minimum experience"


def _toggle_saved(job_id: int, saved: bool):
    response = set_job_saved(job_id, saved)
    if response.status_code != 200:
        st.session_state["notice"] = error_message(response, "Could not update your saved jobs.")


def save_button(job_id: int, is_saved: bool, *, width="content"):
    st.button(
        "Saved" if is_saved else "Save", key=f"save_{job_id}", type="tertiary", width=width,
        icon=":material/bookmark_added:" if is_saved else ":material/bookmark:",
        help="Remove from your saved jobs" if is_saved else "Keep this job in your saved list",
        on_click=_toggle_saved, args=(job_id, not is_saved),
    )


def job_card(job: dict, *, match=None, is_saved=False, has_applied=False):
    job_id = job["id"]
    with st.container(key=f"jobcard_{job_id}", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            theme.html(theme.tile(job.get("company") or job["title"]))
            with st.container(gap=None):
                with st.container(key=f"joblink_{job_id}"):
                    st.page_link(router.page("Job"), label=theme.label(job["title"]), query_params={"id": str(job_id)})
                theme.html(f'<div class="ah-meta"><span>{esc_stored(job.get("company", "Company not given"))}</span><span>{experience_text(job)}</span></div>')
            if has_applied:
                theme.html(theme.chip("Applied", "shortlisted"))
            elif match is not None:
                theme.html(theme.match_chip(match))
            save_button(job_id, is_saved)
        chips = theme.skill_chips(job_filters.skills_of(job))
        if chips:
            theme.html(chips)


def _clear_filters():
    st.session_state.update(jobs_query="", jobs_skills=[], jobs_years="Any", jobs_show="All")


def render():
    theme.page_header("Open jobs", "Open a job to read about it and apply. Your application is scored when you send it.")

    response = list_jobs()
    if response.status_code != 200:
        st.error("Could not load jobs. Refresh the page to try again.")
        return
    jobs = response.json()
    if not jobs:
        theme.empty_state("No jobs are open right now", "New jobs show up here as soon as a recruiter posts them. Check back soon.", "search")
        return

    resumes = _json(my_resumes(), [])
    applied = {a["job_id"] for a in _json(my_applications(), [])}
    saved = set(_json(saved_jobs(), {}).get("job_ids", []))
    fit = {r["job_id"]: r.get("match_score") for r in _json(recommended_jobs(limit=200), {}).get("recommendations", [])} if resumes else {}

    if not resumes:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.info("Upload your resume to see how well each job fits you, and to apply.")
            if st.button("Upload resume", key="jobs_upload", type="primary"):
                router.go("Upload Resume")

    # The filters keep their values when you open a job and come back.
    keep = {"persist_state": "session"}
    c1, c2, c3 = st.columns([2.2, 2, 1.2], vertical_alignment="bottom")
    query = c1.text_input("Search", placeholder="Job title, company or skill", key="jobs_query", icon=":material/search:", **keep)
    skills = c2.multiselect("Skills", job_filters.all_skills(jobs), placeholder="Any skill", key="jobs_skills", **keep)
    years = c3.selectbox("Experience asked for", list(YEARS), key="jobs_years", **keep)
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        show = st.segmented_control("Show", job_filters.SHOW, default="All", required=True, key="jobs_show", label_visibility="collapsed", **keep)
        sort = st.segmented_control("Sort by", job_filters.SORTS, default="Best match" if fit else "Newest", required=True, key="jobs_sort", label_visibility="collapsed", **keep)

    shown = job_filters.select(jobs, query=query, skills=skills, max_years=YEARS[years], show=show, saved=saved, applied=applied, sort=sort, fit=fit)
    st.caption(f"Showing {len(shown)} of {theme.plural(len(jobs), 'job')}." + (" Match compares each job with your newest resume." if fit else ""))

    if not shown:
        if show == "Saved" and not saved:
            theme.empty_state("No saved jobs yet", "Press Save on a job to keep it here.", "search")
        else:
            theme.empty_state("No jobs match these filters", "Try fewer filters or a shorter search.", "search")
        st.button("Clear filters", key="jobs_clear", on_click=_clear_filters)
        return

    filters = (query, tuple(skills), years, show, sort)
    if st.session_state.get("jobs_filters") != filters:
        st.session_state.update(jobs_filters=filters, jobs_limit=PAGE_SIZE)
    limit = st.session_state["jobs_limit"]
    for job in shown[:limit]:
        job_card(job, match=fit.get(job["id"]), is_saved=job["id"] in saved, has_applied=job["id"] in applied)
    if len(shown) > limit and st.button(f"Show more jobs ({len(shown) - limit} left)", key="jobs_more"):
        st.session_state["jobs_limit"] = limit + PAGE_SIZE
        st.rerun()
