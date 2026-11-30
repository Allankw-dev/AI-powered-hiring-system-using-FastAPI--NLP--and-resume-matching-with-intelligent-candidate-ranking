import requests
import streamlit as st

import theme
from api import login, error_message


def render():
    if st.session_state.get("token"):
        st.session_state.pop("just_logged_in", None)
        role = st.session_state.get("role", "candidate")
        st.session_state["page"] = "Admin Panel" if role == "admin" else "Dashboard"
        st.rerun()

    aside, center = st.columns([1, 1.1], gap="large")

    with aside:
        theme.auth_aside('Welcome back.', 'Your applications, your scores and the reasons behind them are where you left them.')

    with center:
        theme.auth_header("Log in", "Use the email and password you signed up with.")

        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", use_container_width=True)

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

                        st.session_state["token"] = data.get("access_token")
                        st.session_state["role"] = data.get("role", "candidate")
                        st.session_state["user_email"] = email
                        st.session_state["just_logged_in"] = True

                        st.rerun()

                    else:
                        detail = error_message(response, f"Login failed. (HTTP {response.status_code})")

                        if response.status_code == 403 and "2FA" in detail:
                            # Admins can only sign in with the one-time code flow.
                            st.warning("Admin accounts sign in with a one-time code sent to their email.")
                            try:
                                st.page_link("pages/admin_2FA_login.py", label="Go to admin sign-in")
                            except Exception:
                                st.info("Open the admin sign-in page to continue.")
                        else:
                            st.error(detail)

                except requests.exceptions.Timeout:
                    st.warning("The server is starting up. Wait about 30 seconds, then try again.")
                except requests.exceptions.ConnectionError:
                    st.error("Could not reach the server. Check your internet connection and try again.")
                except Exception as e:
                    st.error(f"Something unexpected went wrong: {e}")

        c1, c2 = st.columns(2)
        with c1:
            if st.button("Forgot your password?", key="login_forgot", type="tertiary"):
                st.session_state.page = "Forgot Password"
                st.rerun()
        with c2:
            if st.button("Create an account", key="login_signup", type="tertiary"):
                st.session_state.page = "Sign Up"
                st.rerun()
        try:
            st.page_link("pages/admin_2FA_login.py", label="Admin? Sign in with a one-time code")
        except Exception:
            pass
