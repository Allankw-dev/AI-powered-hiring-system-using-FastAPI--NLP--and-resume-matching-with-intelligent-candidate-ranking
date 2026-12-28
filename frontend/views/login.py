import requests
import streamlit as st

import router
import session
import theme
from api import login, error_message


def render():
    if st.session_state.get("token"):
        router.after_login()

    aside, center = st.columns([1, 1.1], gap="large")

    with aside:
        theme.auth_aside('Welcome back.', 'Your applications, your scores and the reasons behind them are where you left them.')

    with center:
        theme.auth_header("Log in", "Use the email and password you signed up with.")

        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", width="stretch")

        if submitted:
            if not email or not password:
                st.warning("Enter both your email and your password.")
            else:
                # Normalize email: fixes case mismatch issues
                email = email.strip().lower()

                try:
                    with st.spinner("Logging you in..."):
                        response = login(email, password)

                    if response.status_code == 200:
                        data = response.json()

                        session.sign_in(data.get("access_token"), data.get("role", "candidate"), email)
                        router.after_login()

                    else:
                        detail = error_message(response, f"Login failed. (HTTP {response.status_code})")

                        if response.status_code == 403 and "2FA" in detail:
                            # Admins can only sign in with the one-time code flow.
                            st.warning("Admin accounts sign in with a one-time code sent to their email.")
                            st.page_link(router.page("Admin Login"), label="Go to admin sign-in")
                        else:
                            st.error(detail)

                except requests.exceptions.Timeout:
                    st.warning("The server is starting up. Wait about 30 seconds, then try again.")
                except requests.exceptions.ConnectionError:
                    st.error("Could not reach the server. Check your internet connection and try again.")
                except requests.RequestException:
                    st.error("Something unexpected went wrong. Try again in a moment.")

        c1, c2 = st.columns(2)
        with c1:
            if st.button("Forgot your password?", key="login_forgot", type="tertiary"):
                router.go("Forgot Password")
        with c2:
            if st.button("Create an account", key="login_signup", type="tertiary"):
                router.go("Sign Up")
        st.page_link(router.page("Admin Login"), label="Admin? Sign in with a one-time code")
