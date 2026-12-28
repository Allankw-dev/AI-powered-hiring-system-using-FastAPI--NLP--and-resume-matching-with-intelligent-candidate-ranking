import base64

import streamlit as st

from api import get_my_profile, update_my_profile, upload_profile_picture, get_my_picture, export_my_data, delete_my_account, error_message
from safe import esc
import router
import session
import theme


def render():
    theme.page_header("Profile", "Your name, email and picture, plus your privacy options.")

    # ── FETCH PROFILE ──
    profile_response = get_my_profile()
    profile = profile_response.json() if profile_response.status_code == 200 else {}
    email = profile.get("email") or st.session_state.get("user_email") or ""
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
        theme.html(
            f'{avatar}<div class="ah-row-title">{esc(full_name or "Your name")}</div><div class="ah-row-sub">{esc(email)}</div>'
        )

        uploaded_pic = st.file_uploader("Profile picture (JPG or PNG)", type=["jpg", "jpeg", "png"], key="pic_upload")
        if uploaded_pic:
            if st.button("Save picture", key="save_pic", width="stretch"):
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
            save = st.form_submit_button("Save changes", type="primary", width="stretch")

        if save:
            r = update_my_profile(new_name, new_email)
            if r.status_code == 200:
                st.session_state["user_email"] = new_email.strip().lower()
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
            "saved jobs, scores, messages and consent records are erased."
        )
        # A form, so the password counts however people leave the box (tabbing to its "show" button does not submit it).
        with st.form("delete_account_form", border=False):
            password = st.text_input("Enter your password to confirm", type="password")
            sure = st.checkbox("I understand that this cannot be undone", value=False)
            with st.container(key="danger"):
                submitted = st.form_submit_button("Permanently delete my account", key="delete_account")
        if submitted and not (password and sure):
            st.error("Enter your password and tick the box to delete your account.")
        elif submitted:
            resp = delete_my_account(password)
            if resp.status_code == 200:
                session.sign_out()
                st.session_state["flash"] = "Your account and all its data have been permanently deleted."
                router.go("Home")
            st.error(error_message(resp, "Could not delete the account."))
