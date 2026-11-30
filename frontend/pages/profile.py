import streamlit as st
import base64
from api import get_my_profile, update_my_profile, upload_profile_picture, get_my_picture, export_my_data, delete_my_account, error_message
from safe import esc
import theme


def render():
    if not st.session_state.get("token"):
        st.warning("Please log in first.")
        st.stop()

    if st.session_state.get("role") != "candidate":
        st.error("Access denied. Candidates only.")
        st.stop()

    theme.page_header("Profile", "Your name, email and picture, plus your privacy options.")

    # ── FETCH PROFILE ──
    profile_response = get_my_profile()
    profile = profile_response.json() if profile_response.status_code == 200 else {}
    email = st.session_state.get("user_email", profile.get("email", "Unknown"))
    full_name = profile.get("full_name", "")
    profile_picture = None
    if profile.get("has_profile_picture"):
        # The picture is fetched with the user's own token (no public URL exists) and
        # embedded as a data: URI. Only PNG/JPEG are accepted, so nothing else can be injected.
        pic = get_my_picture()
        mime = pic.headers.get("content-type", "") if pic.status_code == 200 else ""
        if mime in ("image/png", "image/jpeg"):
            profile_picture = f"data:{mime};base64,{base64.b64encode(pic.content).decode()}"

    left_col, right_col = st.columns([1, 1.6], gap="large")

    with left_col:
        initial = esc((full_name or email or "?").strip()[:1].upper())
        if profile_picture:
            avatar = f'<div class="ah-avatar"><img src="{esc(profile_picture)}" alt="Your profile picture" /></div>'
        else:
            avatar = f'<div class="ah-avatar" aria-hidden="true">{initial}</div>'
        st.markdown(
            f'{avatar}<div class="ah-row-title">{esc(full_name or "Your name")}</div><div class="ah-row-sub">{esc(email)}</div>',
            unsafe_allow_html=True,
        )

        uploaded_pic = st.file_uploader("Profile picture (JPG or PNG)", type=["jpg", "jpeg", "png"], key="pic_upload")
        if uploaded_pic:
            if st.button("Save picture", key="save_pic", use_container_width=True):
                with st.spinner("Uploading..."):
                    r = upload_profile_picture(uploaded_pic)
                if r.status_code == 200:
                    st.session_state["toast"] = "Profile picture updated."
                    st.rerun()
                else:
                    st.error(error_message(r, "Could not upload the picture."))

    with right_col:
        theme.section_title("Your details")
        with st.form("edit_profile_form"):
            new_name = st.text_input("Full name", value=full_name)
            new_email = st.text_input("Email address", value=email)
            save = st.form_submit_button("Save changes", type="primary", use_container_width=True)

        if save:
            r = update_my_profile(new_name, new_email)
            if r.status_code == 200:
                st.session_state["toast"] = "Profile updated."
                st.rerun()
            else:
                st.error(error_message(r, "Could not update your profile."))

    # ── PRIVACY & DATA ──
    st.markdown("---")
    theme.section_title("Privacy & data")
    st.write("You own your data. You can download a copy of everything we hold about you, or erase it all.")

    st.markdown("**Download my data**")
    if st.button("Prepare my data file", key="prepare_export"):
        resp = export_my_data()
        if resp.status_code == 200:
            st.session_state["export_bytes"] = resp.content
        else:
            st.error(error_message(resp, "Could not prepare your data."))
    if st.session_state.get("export_bytes"):
        st.download_button(
            "Download my data (JSON)",
            data=st.session_state["export_bytes"],
            file_name="my-data.json",
            mime="application/json",
            key="download_export",
        )

    st.markdown("**Delete my account**")
    with st.expander("Permanently delete my account and all my data"):
        st.warning(
            "This is immediate and cannot be undone. Your account, resumes (including the files), applications, "
            "scores, messages and consent records are erased."
        )
        delete_password = st.text_input("Enter your password to confirm", type="password", key="delete_password")
        delete_sure = st.checkbox("I understand that this cannot be undone", key="delete_sure", value=False)
        with st.container(key="danger"):
            if st.button("Permanently delete my account", key="delete_account", disabled=not (delete_password and delete_sure)):
                resp = delete_my_account(delete_password)
                if resp.status_code == 200:
                    for key in ("token", "role", "user_email", "export_bytes", "delete_password", "delete_sure"):
                        st.session_state.pop(key, None)
                    st.session_state["flash"] = "Your account and all its data have been permanently deleted."
                    st.session_state["page"] = "Home"
                    st.rerun()
                else:
                    st.error(error_message(resp, "Could not delete the account."))
