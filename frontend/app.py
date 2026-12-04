import streamlit as st

from api import API_BASE_URL
from safe import esc
import chat_widget
import legal_pages
import theme

from pages import home
from pages import login
from pages import sign_up
from pages import dashboard
from pages import jobs
from pages import applications
from pages import upload_resume
from pages import profile
from pages import admin_panel
from pages import forgot_password
from pages import reset_password

st.set_page_config(page_title="AI Hiring System", layout="wide")

# ---------------------------
# GLOBAL STYLES (one stylesheet for the whole app: see theme.py)
# ---------------------------
theme.apply()
if st.session_state.get("flat_style"):
    st.markdown(theme.flat_css(), unsafe_allow_html=True)

# ---------------------------
# SESSION DEFAULTS
# ---------------------------
if "token" not in st.session_state:
    st.session_state.token = None
if "role" not in st.session_state:
    st.session_state.role = None
if "user_email" not in st.session_state:
    st.session_state.user_email = None
if "page" not in st.session_state:
    st.session_state.page = "Home"

# ---------------------------
# AUTO DETECT RESET TOKEN
# ---------------------------
reset_token = st.query_params.get("reset_token", "")
if reset_token and st.session_state.page != "Reset Password":
    st.session_state.page = "Reset Password"

# ---------------------------
# NAV FROM HOME IFRAME
# ---------------------------
# Link from the bottom of an application email: ?unsubscribe=<signed token>
unsubscribe_token = st.query_params.get("unsubscribe", "")
if unsubscribe_token:
    st.session_state.unsubscribe_token = unsubscribe_token
    st.session_state.page = "Unsubscribe"
    st.query_params.clear()

nav_target = st.query_params.get("nav", "")
if nav_target:
    st.query_params.clear()
    st.session_state.page = nav_target
    st.rerun()

# ---------------------------
# HELPERS
# ---------------------------
def is_logged_in():
    return st.session_state.get("token") is not None

def is_admin():
    return st.session_state.get("role") == "admin"

def is_candidate():
    return st.session_state.get("role") == "candidate"

def logout():
    st.session_state.token = None
    st.session_state.role = None
    st.session_state.user_email = None
    st.session_state.page = "Home"
    st.rerun()

def route_guard(page_name: str):
    public_pages = ["Home", "Login", "Sign Up", "Forgot Password", "Reset Password", *legal_pages.PUBLIC_EXTRA_PAGES]
    candidate_pages = ["Dashboard", "Jobs", "Applications", "Upload Resume", "Profile"]
    admin_pages = ["Admin Panel"]

    if page_name in public_pages:
        return

    if page_name in candidate_pages:
        if not is_logged_in():
            st.warning("Please log in first.")
            st.session_state.page = "Login"
            st.rerun()
        if not is_candidate():
            st.error("Access denied. Candidates only.")
            st.session_state.page = "Home"
            st.rerun()

    if page_name in admin_pages:
        if not is_logged_in():
            st.warning("Please log in first.")
            st.session_state.page = "Login"
            st.rerun()
        if not is_admin():
            st.error("Access denied. Admins only.")
            st.session_state.page = "Home"
            st.rerun()

# ---------------------------
# TOP NAVIGATION (shows only what the signed-in person can use)
# ---------------------------
NAV_LABELS = {
    "Home": "Home", "Login": "Log in", "Sign Up": "Create account",
    "Dashboard": "Dashboard", "Jobs": "Jobs", "Applications": "Applications",
    "Upload Resume": "Upload resume", "Profile": "Profile", "Admin Panel": "Admin panel",
}


def nav_pages_for_visitor():
    if is_admin():
        return ["Admin Panel"]
    if is_logged_in():
        return ["Dashboard", "Jobs", "Applications", "Upload Resume", "Profile"]
    return ["Home", "Login", "Sign Up"]


nav_pages = nav_pages_for_visitor()
current_page = st.session_state.page

with st.container(key="topbar"):
    col_brand, col_nav, col_user = st.columns([2.1, 6, 2.4], vertical_alignment="center")

    with col_brand:
        st.markdown(theme.brand_html(), unsafe_allow_html=True)

    with col_nav:
        selected_page = st.radio(
            "Main menu",
            nav_pages,
            index=nav_pages.index(current_page) if current_page in nav_pages else None,
            format_func=lambda p: NAV_LABELS.get(p, p),
            horizontal=True,
            label_visibility="collapsed",
        )

    with col_user:
        if is_logged_in():
            role_label = "Admin" if is_admin() else "Candidate"
            st.markdown(
                f'<div class="ah-who"><b>{role_label}</b>{esc(st.session_state.user_email or "")}</div>',
                unsafe_allow_html=True,
            )
            with st.container(key="logout"):
                if st.button("Log out", key="logout_btn", type="tertiary"):
                    logout()

if selected_page and selected_page != current_page:
    st.session_state.page = selected_page
    st.rerun()

# One-time messages (for example after deleting an account) and the cookie information bar.
if st.session_state.get("toast"):
    st.toast(st.session_state.pop("toast"))
if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))
legal_pages.render_cookie_notice()

# ---------------------------
# ROUTING
# ---------------------------
page = st.session_state.page
route_guard(page)

if page == "Home":
    home.render()
elif page == "Login":
    login.render()
elif page == "Sign Up":
    sign_up.render()
elif page == "Dashboard":
    dashboard.render()
elif page == "Jobs":
    jobs.render()
elif page == "Applications":
    applications.render()
elif page == "Upload Resume":
    upload_resume.render()
elif page == "Profile":
    profile.render()
elif page == "Admin Panel":
    admin_panel.render()
elif page == "Forgot Password":
    forgot_password.render()
elif page == "Reset Password":
    reset_password.render()
elif page in legal_pages.LEGAL_PAGES:
    legal_pages.render_legal(page)
elif page == "Contact":
    legal_pages.render_contact()
elif page == "Unsubscribe":
    legal_pages.render_unsubscribe(API_BASE_URL)
else:
    st.session_state.page = "Home"
    st.rerun()

# Legal links and who runs the service, on every page
st.toggle(
    "Plain style", key="flat_style",
    help="Turns off the soft shadows for a flatter look with clear borders. Your choice lasts until you close the tab.",
)
legal_pages.render_footer()

# ---------------------------
# AI ASSISTANT CHAT BUBBLE
# ---------------------------
chat_widget.render(API_BASE_URL)
