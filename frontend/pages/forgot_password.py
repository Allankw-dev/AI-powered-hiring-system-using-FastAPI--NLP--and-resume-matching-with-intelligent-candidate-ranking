import streamlit as st

import theme
from api import forgot_password


def render():
    _, center, _ = st.columns([1, 1.5, 1])

    with center:
        # Show success state
        if st.session_state.get("forgot_password_sent"):
            theme.auth_header(
                "Check your email",
                "If that address has an account, a reset link is on its way. The link expires in 1 hour.",
            )

            if st.button("Back to log in", key="forgot_back_sent", type="primary", use_container_width=True):
                st.session_state.forgot_password_sent = False
                st.session_state.page = "Login"
                st.rerun()

            if st.button("Send the email again", key="forgot_resend", type="tertiary"):
                st.session_state.forgot_password_sent = False
                st.rerun()
            return

        theme.auth_header(
            "Reset your password",
            "Enter the email you signed up with. If we find it, we will send you a link to choose a new password.",
        )

        with st.form("forgot_password_form"):
            email = st.text_input("Email address")
            submitted = st.form_submit_button("Send reset link", type="primary", use_container_width=True)

        if submitted:
            if not email.strip():
                st.warning("Enter your email address.")
            else:
                with st.spinner("Sending the reset link..."):
                    response = forgot_password(email)

                if response.status_code == 200:
                    st.session_state.forgot_password_sent = True
                    st.rerun()
                else:
                    st.error("Could not send the reset link. Try again in a moment.")

        if st.button("Back to log in", key="forgot_back", type="tertiary"):
            st.session_state.page = "Login"
            st.rerun()
