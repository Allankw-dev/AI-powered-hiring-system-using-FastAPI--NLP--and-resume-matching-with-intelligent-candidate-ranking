import streamlit as st

import theme
from api import sign_up, login, error_message


def render():
    # Redirect if already logged in
    if st.session_state.get("token"):
        role = st.session_state.get("role", "candidate")
        if role == "admin":
            st.session_state["page"] = "Admin Panel"
        else:
            st.session_state["page"] = "Dashboard"
        st.rerun()

    aside, center = st.columns([1, 1.1], gap="large")

    with aside:
        theme.auth_aside('Apply with the reasons in view.', 'Upload your resume once. For every job you apply to, you see your score and what it is made of.')

    with center:
        theme.auth_header("Create your account", "It is free. After signing up you can upload a resume and apply for jobs.")

        with st.form("signup_form"):
            full_name = st.text_input("Full name")
            email = st.text_input("Email address")

            col1, col2 = st.columns(2)
            with col1:
                password = st.text_input("Password", type="password")
            with col2:
                confirm_password = st.text_input("Confirm password", type="password")

            st.caption("Password: at least 8 characters with an uppercase letter, a lowercase letter and a number.")

            # Both boxes start UNTICKED and are separate: nothing is agreed to on your behalf.
            st.markdown(
                'Please read the <a href="?nav=Terms%20of%20Service" target="_blank" rel="noopener">Terms of Service</a> and the '
                '<a href="?nav=Privacy%20Policy" target="_blank" rel="noopener">Privacy Policy</a> (each opens in a new tab).',
                unsafe_allow_html=True,
            )
            accepted_terms = st.checkbox("I have read and agree to the Terms of Service and the Privacy Policy", value=False)
            confirm_adult = st.checkbox("I confirm that I am 18 years old or older", value=False)
            submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)

        if submitted:
            if not full_name or not email or not password or not confirm_password:
                st.warning("Fill in every field.")
            elif password != confirm_password:
                st.error("The two passwords do not match.")
            elif not accepted_terms:
                st.warning("Tick the box to agree to the Terms of Service and the Privacy Policy.")
            elif not confirm_adult:
                st.warning("You must be 18 or older to create an account. Tick the box to confirm.")
            else:
                with st.spinner("Creating your account..."):
                    response = sign_up(full_name, email, password, accepted_terms, confirm_adult)

                if response.status_code in [200, 201]:
                    with st.spinner("Logging you in..."):
                        login_response = login(email, password)
                    if login_response.status_code == 200:
                        data = login_response.json()
                        st.session_state["token"] = data.get("access_token")
                        st.session_state["role"] = data.get("role", "candidate")
                        st.session_state["user_email"] = email
                        role = data.get("role", "candidate")
                        if role == "admin":
                            st.session_state["page"] = "Admin Panel"
                        else:
                            st.session_state["page"] = "Dashboard"
                        st.rerun()
                    else:
                        st.session_state["flash"] = "Your account is ready. Log in to continue."
                        st.session_state["page"] = "Login"
                        st.rerun()
                else:
                    st.error(error_message(response, "Sign up failed."))

        if st.button("I already have an account", key="signup_login", type="tertiary"):
            st.session_state.page = "Login"
            st.rerun()
