import streamlit as st

import theme
from safe import esc, esc_stored, plain
from api import (
    top_candidates,
    shortlist_candidate,
    reject_candidate,
    send_candidate_email,
    create_job,
    list_jobs,
    update_job,
    delete_job,
    error_message,
)

TEMPLATES = {
    "Shortlisted": (
        "Update on your application for {job}",
        "Dear {name},\n\nThank you for applying for {job} at {company}. After reviewing applications, "
        "we are pleased to tell you that you have been shortlisted for the next stage.\n\n"
        "We will contact you soon with the details.\n\nBest regards,\nThe hiring team",
    ),
    "Not selected": (
        "Update on your application for {job}",
        "Dear {name},\n\nThank you for applying for {job} at {company} and for the time you put into your application. "
        "After reviewing applications, we have decided not to take it forward for this role.\n\n"
        "We wish you every success in your search.\n\nBest regards,\nThe hiring team",
    ),
    "Write my own": ("", ""),
}


def _go_toast(message: str):
    st.session_state["toast"] = message
    st.rerun()


# ───────────────────────── applicants ─────────────────────────
def _detail_panel(c: dict):
    app_id = c["application_id"]
    st.markdown(
        '<div class="ah-panel">'
        f'<h3>{esc(c.get("applicant_name", ""))}</h3>'
        f'<div class="meta">{esc(c.get("applicant_email", ""))}<br>{esc_stored(c.get("job_title", ""))}, {esc_stored(c.get("company", ""))}</div>'
        f'<div class="ah-score" style="margin-bottom:.6rem">{theme.show(c.get("overall_score"))}<small>/100 overall</small></div>'
        f'{theme.score_bar(c, tall=True)}{theme.score_legend(c)}'
        '<p class="ah-note" style="margin:.6rem 0 0;font-size:.82rem">The percentage after each part is how much it counts toward the overall score.</p>'
        + (f'<div style="margin-top:1.1rem"><b>Skills found</b>{theme.skill_chips(c.get("matched_skills"))}</div>' if c.get("matched_skills") else "")
        + (f'<div style="margin-top:.9rem"><b>Skills the job asks for that were not found</b>{theme.skill_chips(c.get("missing_skills"), missing=True)}</div>' if c.get("missing_skills") else "")
        + f'<div style="margin-top:1.1rem">{theme.status_chip(c.get("status"), "admin")}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown('<p class="ah-note" style="margin:.6rem 0 .8rem">The score helps you sort. Read the resume before you decide.</p>', unsafe_allow_html=True)

    confirm_key = f"confirm_reject_{app_id}"
    b1, b2 = st.columns(2)
    with b1:
        if st.button("Shortlist", key=f"shortlist_{app_id}", type="primary", use_container_width=True):
            r = shortlist_candidate(app_id)
            if r.status_code == 200:
                _go_toast(f"{c.get('applicant_name', 'Applicant')} is shortlisted.")
            else:
                st.error(error_message(r, "Could not shortlist this applicant."))
    with b2:
        with st.container(key="danger-zone"):
            if st.button("Reject", key=f"reject_{app_id}", use_container_width=True):
                st.session_state[confirm_key] = True

    if st.session_state.get(confirm_key):
        st.warning(f"Reject {plain(c.get('applicant_name', 'this applicant'))}? You can still shortlist them later.")
        y, n = st.columns(2)
        with y:
            with st.container(key="danger-zone-yes"):
                if st.button("Yes, reject", key=f"reject_yes_{app_id}", use_container_width=True):
                    r = reject_candidate(app_id)
                    st.session_state.pop(confirm_key, None)
                    if r.status_code == 200:
                        _go_toast(f"{c.get('applicant_name', 'Applicant')} is rejected.")
                    else:
                        st.error(error_message(r, "Could not reject this applicant."))
        with n:
            if st.button("Cancel", key=f"reject_no_{app_id}", use_container_width=True):
                st.session_state.pop(confirm_key, None)
                st.rerun()

    with st.expander("Email this applicant"):
        template = st.selectbox("Template", list(TEMPLATES), key=f"tpl_{app_id}")
        subject_t, body_t = TEMPLATES[template]
        fill = dict(
            name=plain(c.get("applicant_name", "Candidate")),
            job=plain(c.get("job_title", "the role")),
            company=plain(c.get("company", "our company")),
        )
        # The widget keys include the template, so changing the template refreshes the text.
        subject = st.text_input("Subject", value=subject_t.format(**fill), key=f"subj_{app_id}_{template}")
        body = st.text_area("Message", value=body_t.format(**fill), height=260, key=f"body_{app_id}_{template}")
        if st.button("Send email", key=f"send_{app_id}", type="primary"):
            if not subject.strip() or not body.strip():
                st.warning("Write a subject and a message first.")
            else:
                r = send_candidate_email(app_id, subject, body)
                if r.status_code == 200:
                    st.success("Email sent.")
                else:
                    st.error(error_message(r, "Could not send the email."))


def _applicants_tab(jobs: list):
    job_labels = {"All jobs": None}
    job_labels.update({f"{plain(j['title'])} at {plain(j['company'])}": j["id"] for j in jobs})
    choice = st.selectbox("Job", list(job_labels), key="admin_job_filter")

    response = top_candidates(job_id=job_labels[choice], limit=50)
    if response.status_code != 200:
        st.error(error_message(response, "Admin access required."))
        return

    candidates = response.json()
    if not candidates:
        theme.empty_state("No applicants yet", "Applications appear here, best match first, as soon as candidates apply.")
        return

    ids = [c["application_id"] for c in candidates]
    if st.session_state.get("review_id") not in ids:
        st.session_state["review_id"] = ids[0]
    selected = next(c for c in candidates if c["application_id"] == st.session_state["review_id"])

    list_col, detail_col = st.columns([1.5, 1], gap="large")

    with list_col:
        st.caption(f"{theme.plural(len(candidates), 'applicant')}, best match first.")
        for index, c in enumerate(candidates, start=1):
            app_id = c["application_id"]
            is_sel = app_id == selected["application_id"]
            with st.container(key=f"cand_{'sel_' if is_sel else ''}{app_id}"):
                # Rank is per job, so it is only shown when one job is selected.
                if choice == "All jobs":
                    info_col, act_col = st.columns([3.8, 1.05], vertical_alignment="center")
                else:
                    rank_col, info_col, act_col = st.columns([0.45, 3.4, 1.05], vertical_alignment="center")
                    with rank_col:
                        st.markdown(f'<span class="ah-rank">{c.get("ranking_position") or index}</span>', unsafe_allow_html=True)
                with info_col:
                    job_part = f'{esc_stored(c.get("job_title", ""))}' if choice == "All jobs" else ""
                    st.markdown(
                        f'<div class="ah-row-title" style="font-size:1rem">{esc(c.get("applicant_name", ""))}</div>'
                        + (f'<div class="ah-row-sub">{job_part}</div>' if job_part else "")
                        + f'<div class="ah-row-score" style="margin-top:.45rem"><span class="ah-score" style="font-size:1.15rem;text-align:left">{theme.show(c.get("overall_score"))}</span>'
                        f'{theme.score_bar(c)}</div>',
                        unsafe_allow_html=True,
                    )
                with act_col:
                    if st.button("Reviewing" if is_sel else "Review", key=f"review_{app_id}", disabled=is_sel, use_container_width=True):
                        st.session_state["review_id"] = app_id
                        st.rerun()

    with detail_col:
        _detail_panel(selected)


# ───────────────────────── jobs ─────────────────────────
def _jobs_tab(jobs: list):
    with st.expander("Post a new job", expanded=not jobs):
        with st.form("create_job_form", clear_on_submit=True):
            title = st.text_input("Job title")
            company = st.text_input("Company name")
            description = st.text_area("Job description", height=180)
            required_skills = st.text_input("Required skills", placeholder="python, sql, excel", help="Separate skills with commas.")
            min_experience = st.number_input("Minimum experience (years)", min_value=0, max_value=50, step=1)
            submitted = st.form_submit_button("Post job", type="primary")

        if submitted:
            if not title.strip() or not company.strip() or not description.strip():
                st.warning("Fill in the job title, company name and description.")
            else:
                response = create_job(
                    title=title,
                    company=company,
                    description=description,
                    required_skills=required_skills,
                    min_experience=min_experience,
                )
                if response.status_code in [200, 201]:
                    _go_toast("Job posted.")
                else:
                    st.error(error_message(response, "Could not post the job."))

    theme.section_title("Posted jobs")
    if not jobs:
        theme.empty_state("No jobs posted yet", "Post your first job above. Candidates see it as soon as it is saved.")
        return

    for job in jobs:
        jid = job["id"]
        skills = [s.strip() for s in (job.get("required_skills") or "").split(",") if s.strip()]
        years = job.get("min_experience", 0) or 0
        with st.container(key=f"jobcard_{jid}"):
            st.markdown(
                f'<div class="ah-row-title" style="font-size:1.2rem">{esc_stored(job.get("title", ""))}</div>'
                f'<div class="ah-meta"><span>{esc_stored(job.get("company", ""))}</span><span>{years:g} {"year" if years == 1 else "years"} minimum</span></div>'
                + theme.skill_chips(skills),
                unsafe_allow_html=True,
            )
            with st.expander("Edit or delete this job"):
                st.text(plain(job.get("description", "")))  # literal text: no HTML or markdown is interpreted
                with st.form(key=f"edit_form_{jid}"):
                    new_title = st.text_input("Title", value=plain(job.get("title", "")))
                    new_company = st.text_input("Company", value=plain(job.get("company", "")))
                    new_description = st.text_area("Description", value=plain(job.get("description", "")), height=150)
                    new_skills = st.text_input("Required skills", value=plain(job.get("required_skills", "")))
                    new_experience = st.number_input("Minimum experience (years)", value=int(years), min_value=0)
                    save = st.form_submit_button("Save changes", type="primary")
                if save:
                    r = update_job(jid, new_title, new_company, new_description, new_skills, new_experience)
                    if r.status_code == 200:
                        _go_toast("Job updated.")
                    else:
                        st.error(error_message(r, "Could not update the job."))

                with st.container(key="danger-zone-job" + str(jid)):
                    if st.button("Delete this job", key=f"delete_{jid}"):
                        r = delete_job(jid)
                        if r.status_code == 200:
                            _go_toast("Job deleted.")
                        else:
                            st.error(error_message(r, "Could not delete the job."))


def render():
    if "token" not in st.session_state or not st.session_state.get("token"):
        st.warning("Please log in first.")
        return

    if st.session_state.get("role", "") != "admin":
        st.error("Access denied. Admin only.")
        return

    theme.page_header("Admin panel", "Review applicants, best match first, and manage the jobs candidates see.")

    jobs_response = list_jobs()
    jobs = jobs_response.json() if jobs_response.status_code == 200 else []
    if jobs_response.status_code != 200:
        st.warning("Could not load jobs.")

    tab_applicants, tab_jobs = st.tabs(["Applicants", "Jobs"])
    with tab_applicants:
        _applicants_tab(jobs)
    with tab_jobs:
        _jobs_tab(jobs)
