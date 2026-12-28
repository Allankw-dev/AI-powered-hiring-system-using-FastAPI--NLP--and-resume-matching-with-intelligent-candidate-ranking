import streamlit as st

import insights
import router
import theme
from api import error_message, list_jobs, my_applications, withdraw_application


@st.dialog("Withdraw this application?")
def _confirm_withdraw(app_id: int):
    st.write("The recruiter will see that you withdrew. You can apply again later if the job is still open.")
    with st.container(horizontal=True):
        with st.container(key="danger_withdraw", width="content"):
            withdraw = st.button("Withdraw application", key="withdraw_yes")
        if st.button("Keep it", key="withdraw_no"):
            st.rerun()
    if withdraw:
        response = withdraw_application(app_id)
        if response.status_code == 200:
            st.session_state["toast"] = "Application withdrawn."
            st.rerun()
        st.error(error_message(response, "Could not withdraw the application."))


def render():
    theme.page_header("Your applications", "Each job you applied for, with your score, what was found in your resume and where it stands.")

    response = my_applications()
    if response.status_code != 200:
        st.error(error_message(response, "Could not load your applications."))
        return
    apps = response.json()
    if not apps:
        theme.empty_state("You have not applied yet", "Browse the open jobs and apply with one of your resumes. Your applications will be listed here.", "plane")
        if st.button("Browse jobs", key="apps_browse", type="primary"):
            router.go("Jobs")
        return

    jobs_response = list_jobs()
    jobs_by_id = {j["id"]: j for j in jobs_response.json()} if jobs_response.status_code == 200 else {}

    theme.html(theme.score_key())
    for a in apps:
        app_id, status = a["id"], insights.status_group(a.get("status"))
        with st.container(key=f"mine_{app_id}"):
            theme.html(theme.application_row(a, jobs_by_id.get(a.get("job_id")), detail=True))
            if status != "withdrawn":
                with st.expander("See the four parts, and what could raise this score"):
                    theme.html(theme.gauges(a))
                    tips = "".join(f"<li>{theme.esc_stored(t)}</li>" for t in insights.improvement_tips(a))
                    theme.html(f'<ul class="ah-tips">{tips}</ul>')
                    st.caption("Only add things that are true. A person reads every application.")
            with st.container(horizontal=True):
                if a.get("job_id") in jobs_by_id:
                    st.page_link(router.page("Job"), label="Open the job", query_params={"id": str(a["job_id"])})
                if status in ("waiting", "shortlisted") and st.button("Withdraw", key=f"withdraw_{app_id}", type="tertiary"):
                    _confirm_withdraw(app_id)

    theme.html(
        '<p class="ah-note" style="margin-top:1rem">The score is a way to sort applications. A person reads every application '
        "and makes the decision. A score on its own never rejects an application.</p>"
    )
