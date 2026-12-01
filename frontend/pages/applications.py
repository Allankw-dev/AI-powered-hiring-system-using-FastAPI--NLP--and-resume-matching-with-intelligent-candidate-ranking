import streamlit as st

import theme
from api import list_jobs, my_applications, error_message


def render():
    theme.page_header("Your applications", "Each job you applied for, with your score and what was found in your resume.", illustration="plane")

    if not st.session_state.get("token"):
        st.warning("Please log in first.")
        return

    apps_response = my_applications()
    if apps_response.status_code != 200:
        st.error(error_message(apps_response, "Could not load your applications."))
        return

    apps = apps_response.json()
    if not apps:
        theme.empty_state("You have not applied yet", "Browse the open jobs and apply with one of your resumes. Your applications will be listed here.", "plane")
        if st.button("Browse jobs", key="apps_browse", type="primary"):
            st.session_state.page = "Jobs"
            st.rerun()
        return

    jobs_response = list_jobs()
    jobs_by_id = {j["id"]: j for j in jobs_response.json()} if jobs_response.status_code == 200 else {}

    st.markdown(
        theme.ledger([theme.application_row(a, jobs_by_id.get(a.get("job_id")), detail=True) for a in apps]),
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="ah-note" style="margin-top:1rem">The score is a way to sort applications. A person reads every application '
        "and makes the decision. A score on its own never rejects an application.</p>",
        unsafe_allow_html=True,
    )
