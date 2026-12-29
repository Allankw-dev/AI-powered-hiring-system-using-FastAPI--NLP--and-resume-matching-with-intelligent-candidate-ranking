import streamlit as st

import chat_widget
import legal_pages
import router
import session
import theme
from api import API_BASE_URL
from views import (
    admin_2FA_login,
    admin_panel,
    applications,
    dashboard,
    forgot_password,
    home,
    job,
    jobs,
    login,
    profile,
    reset_password,
    sign_up,
    upload_resume,
)
from safe import esc

st.set_page_config(page_title="AI Hiring System", layout="wide")
theme.apply()
session.defaults()


def _legal(name: str):
    return lambda: legal_pages.render_legal(name)


name, current = router.start({
    "Home": home.render, "Login": login.render, "Sign Up": sign_up.render, "Forgot Password": forgot_password.render,
    "Reset Password": reset_password.render, "Admin Login": admin_2FA_login.render, "Dashboard": dashboard.render,
    "Jobs": jobs.render, "Job": job.render, "Applications": applications.render, "Upload Resume": upload_resume.render,
    "Profile": profile.render, "Admin Panel": admin_panel.render,
    **{title: _legal(title) for title in legal_pages.LEGAL_PAGES},
    "Contact": legal_pages.render_contact, "Unsubscribe": lambda: legal_pages.render_unsubscribe(API_BASE_URL),
})

# ── Links from our emails point at the home page: ?reset_token=... and ?unsubscribe=... (?nav=... is from older versions) ──
if name == "Home":
    if st.query_params.get("reset_token"):
        router.go("Reset Password", reset_token=st.query_params["reset_token"])
    if st.query_params.get("unsubscribe"):
        st.session_state["unsubscribe_token"] = st.query_params["unsubscribe"]  # kept out of the address bar
        router.go("Unsubscribe")
    if st.query_params.get("nav") in router.ROUTES:
        router.go(st.query_params["nav"])

session.restore()
session.mount()

# ── Who may open what. After logging in, people continue to the page they wanted. ──
role = session.role()
elsewhere = router.denied(name, role)
if elsewhere:
    if role is None:
        st.session_state["after_login"] = (name, dict(st.query_params))
        st.session_state.setdefault("notice", "Log in to open that page.")
    router.go(elsewhere)

# ── Top bar: only what this person can use. On phones the menu becomes a bar at the bottom. ──
with st.container(key="topbar", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
    theme.html(theme.brand_html())
    with st.container(key="mainnav", horizontal=True, gap="xxsmall", width="content"):
        for target, label in router.MENU[role]:
            here = target == name or (target == "Jobs" and name == "Job")
            with st.container(key=f"nav_{'on' if here else 'off'}_{target.replace(' ', '_')}", width="content"):
                st.page_link(router.page(target), label=label, icon=router.ROUTES[target][2])
    if role:
        with st.container(key="account", horizontal=True, vertical_alignment="center", width="content"):
            theme.html(f'<div class="ah-who">{esc(st.session_state.user_email or "")}</div>')
            if st.button("Log out", key="logout_btn", type="tertiary"):
                session.sign_out()
                router.go("Home")

# One-time messages, for example after deleting an account.
if st.session_state.get("toast"):
    st.toast(st.session_state.pop("toast"))
if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))
if st.session_state.get("notice"):
    st.info(st.session_state.pop("notice"))

current.run()

legal_pages.render_cookie_notice()
legal_pages.render_footer()
chat_widget.render(API_BASE_URL)
