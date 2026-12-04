import streamlit as st

import theme
from safe import esc, esc_stored
from api import upload_resume, my_resumes, my_applications, delete_resume, error_message

FLAG_TEXT = {
    "missing_email": "No email address found",
    "missing_phone": "No phone number found",
    "future_dates_detected": "A date in the future",
    "suspicious_date_range": "A very long span of dates",
    "inconsistent_experience_years": "Years of experience that do not match the dates",
    "unrealistic_experience_claim": "A very large claim of experience",
    "resume_too_short": "Very little text",
    "resume_very_short": "Very little text",
    "resume_too_long": "Very long",
    "resume_used_by_another_account": "This file was already used by another account",
}
CHECK_LABEL = {"verified": "Checks passed", "pending": "Waiting for a person to review", "flagged": "Needs a closer look"}


def _flag_text(flag: str) -> str:
    return FLAG_TEXT.get(flag, str(flag).replace("_", " ").capitalize())


def render():
    theme.page_header("Upload resume", "Upload a PDF or text file. We read it to find your skills and years of experience.", illustration="sheet")

    if not st.session_state.get("token"):
        st.warning("Please log in first.")
        return

    uploaded_file = st.file_uploader("Resume file (PDF or TXT)", type=["pdf", "txt"])

    if st.button("Upload resume", key="upload_btn", type="primary", disabled=uploaded_file is None):
        with st.spinner("Reading your resume..."):
            response = upload_resume(uploaded_file)
        if response.status_code == 200:
            result = response.json()
            skills = result.get("skills") or []
            flags = result.get("risk_flags") or []
            st.success(f"Uploaded {result.get('file_name', 'your resume')}.")
            st.markdown(
                '<div class="ah-panel">'
                f"<h3>What we found</h3>"
                f'<div class="meta">{esc(theme.years(result.get("experience_years", 0)))} years of experience</div>'
                + (f"<b>Skills</b>{theme.skill_chips(skills)}" if skills else "<p class=\"ah-note\">No known skills were found in the text.</p>")
                + (
                    '<p class="ah-note" style="margin-top:1rem"><b>Worth a second look:</b> '
                    + esc(", ".join(_flag_text(f) for f in flags))
                    + ". If one of these is a mistake in your file, fix it and upload the file again.</p>"
                    if flags else ""
                )
                + "</div>",
                unsafe_allow_html=True,
            )
        else:
            st.error(error_message(response, "Upload failed."))

    theme.section_title("Your resumes")
    response = my_resumes()
    if response.status_code != 200:
        st.error("Could not load your resumes. Refresh the page to try again.")
        return

    resumes = response.json()
    if not resumes:
        theme.empty_state("No resumes yet", "Upload one above. You need at least one before you can apply for a job.", "sheet")
        return

    kinds = {"verified": "shortlisted", "flagged": "pending"}
    apps_response = my_applications()
    used = {}
    if apps_response.status_code == 200:
        for application in apps_response.json():
            used[application["resume_id"]] = used.get(application["resume_id"], 0) + 1

    for r in resumes:
        rid = r["id"]
        status = str(r.get("verification_status", "pending")).lower()
        name = r.get("file_name", "")
        count = used.get(rid, 0)
        sub = f'{esc(theme.years(r.get("experience_years", 0)))} years of experience found' + (f", used in {theme.plural(count, 'application')}" if count else "")
        with st.container(key=f"resume_{rid}"):
            st.markdown(theme.ledger([
                '<div class="ah-card"><div class="ah-card-head">'
                f'{theme.tile(name)}'
                f'<div class="grow"><div class="ah-row-title">{esc_stored(name)}</div><div class="ah-row-sub">{sub}</div></div>'
                f'{theme.chip(CHECK_LABEL.get(status, "Waiting for a person to review"), kinds.get(status, "submitted"))}'
                "</div></div>"
            ]), unsafe_allow_html=True)
            if not count:
                with st.expander("Delete this resume"):
                    st.write("This removes the file and everything we read from it. It cannot be undone.")
                    sure = st.checkbox("Yes, delete this resume", key=f"del_sure_{rid}", value=False)
                    with st.container(key=f"danger-resume-{rid}"):
                        if st.button("Delete resume", key=f"del_{rid}", disabled=not sure):
                            resp = delete_resume(rid)
                            if resp.status_code == 200:
                                st.session_state["toast"] = "Resume deleted."
                                st.rerun()
                            else:
                                st.error(error_message(resp, "Could not delete the resume."))
