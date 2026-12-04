import streamlit as st

import theme
from api import my_resumes, my_applications, list_jobs, get_my_profile, recommended_jobs
from safe import esc, esc_stored


def _go(page: str):
    st.session_state.page = page
    st.rerun()


def render():
    if not st.session_state.get("token"):
        st.warning("Please log in first.")
        st.stop()

    if st.session_state.get("role") != "candidate":
        st.error("Access denied. Candidates only.")
        st.stop()

    # ── FETCH DATA ──
    resumes_response = my_resumes()
    applications_response = my_applications()
    jobs_response = list_jobs()
    profile_response = get_my_profile()

    resumes = resumes_response.json() if resumes_response.status_code == 200 else []
    apps = applications_response.json() if applications_response.status_code == 200 else []
    jobs = jobs_response.json() if jobs_response.status_code == 200 else []
    jobs_by_id = {j["id"]: j for j in jobs}

    full_name = (profile_response.json().get("full_name") or "") if profile_response.status_code == 200 else ""
    first_name = full_name.split()[0] if full_name.split() else ""

    theme.page_header(
        f"Hello, {first_name}" if first_name else "Dashboard",
        f"You have uploaded {theme.plural(len(resumes), 'resume')} and sent {theme.plural(len(apps), 'application')}. "
        f"{theme.plural(len(jobs), 'job')} {'is' if len(jobs) == 1 else 'are'} open.",
        illustration="candidate",
    )

    answered = sum(1 for a in apps if str(a.get("status", "")).lower() in ("shortlisted", "rejected"))
    st.markdown(theme.journey(len(resumes), len(apps), answered), unsafe_allow_html=True)

    # ── NEXT STEP: the one thing to do now ──
    if applications_response.status_code != 200:
        st.error("Could not load your applications. Refresh the page to try again.")
    elif not resumes:
        theme.empty_state(
            "Start with your resume",
            "Every application is scored against the job using your resume, so upload it before you apply.",
            "sheet",
        )
        if st.button("Upload resume", key="dash_upload", type="primary"):
            _go("Upload Resume")
    elif not apps:
        theme.empty_state(
            "Find a job to apply for",
            "Pick an open job and choose which resume to send. You will see your score for it straight away.",
            "search",
        )
        if st.button("Browse jobs", key="dash_browse", type="primary"):
            _go("Jobs")
    else:
        theme.section_title("Your latest applications")
        st.markdown(
            theme.ledger([theme.application_row(a, jobs_by_id.get(a.get("job_id"))) for a in apps[:5]]),
            unsafe_allow_html=True,
        )
        c1, c2, _ = st.columns([1.2, 1.2, 3])
        with c1:
            if st.button("See all applications", key="dash_all", use_container_width=True):
                _go("Applications")
        with c2:
            if st.button("Browse jobs", key="dash_browse", type="primary", use_container_width=True):
                _go("Jobs")

    # ── BEST MATCHES: open jobs that fit the newest resume, before applying ──
    if resumes:
        rec_response = recommended_jobs(limit=3)
        recs = rec_response.json().get("recommendations", []) if rec_response.status_code == 200 else []
        if recs:
            theme.section_title("Best matches for your resume")
            st.markdown('<p class="ah-note">Open jobs you have not applied to yet, ordered by how well your newest resume fits.</p>', unsafe_allow_html=True)
            for r in recs:
                with st.container(key=f"jobcard_rec_{r['job_id']}"):
                    left, right = st.columns([4, 1.3], vertical_alignment="center")
                    with left:
                        st.markdown(
                            f'<div class="ah-card-head">{theme.tile(r.get("company") or r.get("job_title"))}'
                            f'<div class="grow"><div class="ah-row-title">{esc_stored(r.get("job_title", ""))}</div>'
                            f'<div class="ah-row-sub">{esc_stored(r.get("company", ""))}</div></div>{theme.match_chip(r.get("match_score"))}</div>'
                            + (f'<div class="ah-note" style="margin-top:.5rem">Not found in your resume: {esc_stored(", ".join(r.get("missing_skills") or []))}</div>' if r.get("missing_skills") else ""),
                            unsafe_allow_html=True,
                        )
                    with right:
                        if st.button("See this job", key=f"rec_open_{r['job_id']}", use_container_width=True):
                            st.session_state["jobs_prefill"] = r.get("job_title", "")
                            _go("Jobs")
