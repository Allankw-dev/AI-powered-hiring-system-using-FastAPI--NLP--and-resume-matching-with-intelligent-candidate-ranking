import requests
import streamlit as st

import router
import session
import theme
from api import admin_request_otp, admin_verify_otp, error_message


def _start_over():
    for key in ("admin_email", "otp_code"):
        st.session_state.pop(key, None)


def _ask_for_code():
    st.caption("Step 1 of 2: enter your admin email and password. We will email you a 6-digit code.")
    with st.form("admin_password_form"):
        email = st.text_input("Admin email").strip().lower()
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Send me a code", type="primary", width="stretch")
    if not submitted:
        return
    if not email or not password:
        st.warning("Enter both your email and your password.")
        return
    with st.spinner("Checking your details..."):
        response = admin_request_otp(email, password)
    if response.status_code == 200:
        st.session_state["admin_email"] = email
        st.rerun()
    st.error(error_message(response, "Could not send a code."))


def _enter_code(email: str):
    st.caption(f"Step 2 of 2: enter the 6-digit code sent to {email}. It expires in 5 minutes.")
    with st.form("admin_code_form"):
        code = st.text_input("Code", max_chars=6, key="otp_code", autocomplete="one-time-code").strip()
        submitted = st.form_submit_button("Verify and sign in", type="primary", width="stretch")
    st.button("Start over", key="otp_restart", type="tertiary", on_click=_start_over)
    if not submitted:
        return
    if not code:
        st.warning("Enter the code from the email.")
        return
    with st.spinner("Checking the code..."):
        response = admin_verify_otp(email, code)
    if response.status_code == 200:
        data = response.json()
        session.sign_in(data["access_token"], data.get("role", "admin"), email)
        st.session_state.pop("admin_email", None)
        router.after_login()
    st.error(error_message(response, "That code did not work."))


def render():
    if session.role():
        router.after_login()
    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        theme.auth_header("Admin sign-in", "Admin accounts sign in with a password and a one-time code sent to their email.")
        try:
            if st.session_state.get("admin_email"):
                _enter_code(st.session_state["admin_email"])
            else:
                _ask_for_code()
        except requests.exceptions.Timeout:
            st.warning("The server is starting up. Wait about 30 seconds, then try again.")
        except requests.exceptions.ConnectionError:
            st.error("Could not reach the server. Check your connection and try again.")
