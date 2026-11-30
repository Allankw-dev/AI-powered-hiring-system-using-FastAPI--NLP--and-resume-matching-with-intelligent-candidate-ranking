import streamlit as st

import theme
from api import reset_password, error_message


def render():
    # Get token from URL
    token = st.query_params.get("reset_token", "")

    _, center, _ = st.columns([1, 1.5, 1])

    with center:
        # Check if already reset successfully
        if st.session_state.get("password_reset_success"):
            theme.auth_header("Password updated", "You can now log in with your new password.")
            if st.button("Log in", key="reset_login", type="primary", use_container_width=True):
                st.session_state.password_reset_success = False
                st.session_state.page = "Login"
                st.rerun()
            return

        if not token:
            theme.auth_header("This link does not work", "The reset link is missing or has expired. Reset links work once and last 1 hour.")
            if st.button("Request a new link", key="reset_new_link", type="primary", use_container_width=True):
                st.session_state.page = "Forgot Password"
                st.rerun()
            return

        theme.auth_header("Choose a new password")

        with st.form("reset_password_form"):
            new_password = st.text_input("New password", type="password")
            confirm_password = st.text_input("Confirm new password", type="password")
            st.caption("At least 8 characters with an uppercase letter, a lowercase letter and a number.")
            submitted = st.form_submit_button("Save new password", type="primary", use_container_width=True)

        if submitted:
            if not new_password or not confirm_password:
                st.warning("Fill in both fields.")
            elif new_password != confirm_password:
                st.error("The two passwords do not match.")
            else:
                with st.spinner("Saving your new password..."):
                    response = reset_password(token, new_password)

                if response.status_code == 200:
                    st.session_state.password_reset_success = True
                    st.query_params.clear()  # the one-time token must not stay in the address bar / history
                    st.rerun()
                else:
                    st.error(error_message(response, "Could not reset the password."))

        if st.button("Back to log in", key="reset_back", type="tertiary"):
            st.session_state.page = "Login"
            st.rerun()
