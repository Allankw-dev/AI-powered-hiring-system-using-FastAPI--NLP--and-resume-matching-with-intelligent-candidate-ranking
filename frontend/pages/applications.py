import streamlit as st

import insights
import theme
from api import list_jobs, my_applications, withdraw_application, error_message


def render():
    theme.page_header("Your applications", "Each job you applied for, with your score, what was found in your resume and where it stands.", illustration="plane")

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

    for a in apps:
        app_id = a["id"]
        status = str(a.get("status", "")).lower()
        with st.container(key=f"mine_{app_id}"):
            st.markdown(theme.ledger([theme.application_row(a, jobs_by_id.get(a.get("job_id")), detail=True)]), unsafe_allow_html=True)

            if status != "withdrawn":
                with st.expander("How could this score go up?"):
                    tips = "".join(f"<li>{theme.esc(t)}</li>" for t in insights.improvement_tips(a))
                    st.markdown(f'<ul class="ah-tips">{tips}</ul>', unsafe_allow_html=True)
                    st.caption("Only add things that are true. A person reads every application.")

            if status not in ("withdrawn", "rejected"):
                with st.expander("Withdraw this application"):
                    st.write("The recruiter will see that you withdrew. You can apply again later if the job is still open.")
                    sure = st.checkbox("Yes, withdraw this application", key=f"withdraw_sure_{app_id}", value=False)
                    with st.container(key=f"danger-withdraw-{app_id}"):
                        if st.button("Withdraw", key=f"withdraw_{app_id}", disabled=not sure):
                            r = withdraw_application(app_id)
                            if r.status_code == 200:
                                st.session_state["toast"] = "Application withdrawn."
                                st.rerun()
                            else:
                                st.error(error_message(r, "Could not withdraw the application."))

    st.markdown(
        '<p class="ah-note" style="margin-top:1rem">The score is a way to sort applications. A person reads every application '
        "and makes the decision. A score on its own never rejects an application.</p>",
        unsafe_allow_html=True,
    )
