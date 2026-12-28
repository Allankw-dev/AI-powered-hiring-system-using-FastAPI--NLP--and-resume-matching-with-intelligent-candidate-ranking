"""Pages and their addresses. Every page has a real URL, so refresh, Back and shared links work.

Code refers to pages by name ("Jobs"); only this file knows the addresses.
"""
import streamlit as st

# name -> (address, title in the browser tab, icon)
ROUTES = {
    "Home": ("", "AI Hiring System", ":material/home:"),
    "Login": ("login", "Log in", ":material/login:"),
    "Sign Up": ("sign-up", "Create account", ":material/person_add:"),
    "Forgot Password": ("forgot-password", "Reset your password", ":material/lock_reset:"),
    "Reset Password": ("reset-password", "Choose a new password", ":material/lock_reset:"),
    "Admin Login": ("admin_2FA_login", "Admin sign-in", ":material/admin_panel_settings:"),
    "Dashboard": ("dashboard", "Dashboard", ":material/space_dashboard:"),
    "Jobs": ("jobs", "Open jobs", ":material/work:"),
    "Job": ("job", "Job", ":material/work:"),
    "Applications": ("applications", "Your applications", ":material/send:"),
    "Upload Resume": ("resumes", "Your resumes", ":material/description:"),
    "Profile": ("profile", "Profile", ":material/person:"),
    "Admin Panel": ("admin", "Admin panel", ":material/groups:"),
    "Privacy Policy": ("privacy-policy", "Privacy Policy", ":material/shield:"),
    "Terms of Service": ("terms-of-service", "Terms of Service", ":material/gavel:"),
    "Cookie Policy": ("cookie-policy", "Cookie Policy", ":material/cookie:"),
    "Refund Policy": ("refund-policy", "Refund Policy", ":material/receipt_long:"),
    "Contact": ("contact", "Contact", ":material/mail:"),
    "Unsubscribe": ("unsubscribe", "Unsubscribe", ":material/unsubscribe:"),
}
CANDIDATE_PAGES = ("Dashboard", "Jobs", "Job", "Applications", "Upload Resume", "Profile")
ADMIN_PAGES = ("Admin Panel",)

# What the menu shows: (page, label)
MENU = {
    None: (("Home", "Home"), ("Login", "Log in"), ("Sign Up", "Create account")),
    "candidate": (("Dashboard", "Dashboard"), ("Jobs", "Jobs"), ("Applications", "Applications"), ("Upload Resume", "Resumes"), ("Profile", "Profile")),
    "admin": (("Admin Panel", "Admin panel"),),
}


def name_for(address: str) -> str:
    """The page name for an address ('' is Home). Unknown addresses go Home."""
    return next((name for name, (path, _t, _i) in ROUTES.items() if path == address), "Home")


def home_for(role) -> str:
    return "Admin Panel" if role == "admin" else "Dashboard"


def denied(name: str, role) -> str | None:
    """Where to send somebody who may not open this page, or None if they may."""
    if name in CANDIDATE_PAGES and role != "candidate":
        return "Admin Panel" if role == "admin" else "Login"
    if name in ADMIN_PAGES and role != "admin":
        return "Dashboard" if role == "candidate" else "Admin Login"
    return None


def start(render: dict):
    """Register every page and return the name of the one being visited."""
    pages = {
        name: st.Page(render[name], title=title, icon=icon, url_path=path or None, default=name == "Home")
        for name, (path, title, icon) in ROUTES.items()
    }
    st.session_state["_pages"] = pages
    current = st.navigation(list(pages.values()), position="hidden")
    return name_for(current.url_path), current


def page(name: str):
    return st.session_state["_pages"][name]


def go(name: str, **query):
    """Open a page. Ends the current run."""
    st.switch_page(page(name), query_params={k: str(v) for k, v in query.items()} or None)


def after_login() -> None:
    """Continue to the page somebody wanted before they had to log in, otherwise to their own start page."""
    role = st.session_state.get("role")
    name, query = st.session_state.pop("after_login", None) or (home_for(role), {})
    st.session_state.pop("notice", None)
    if denied(name, role):
        name, query = home_for(role), {}
    go(name, **query)
