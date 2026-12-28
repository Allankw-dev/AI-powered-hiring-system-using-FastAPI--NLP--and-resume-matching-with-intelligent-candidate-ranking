"""Who is signed in, and remembering it across a page refresh.

The login token (valid 30 minutes) is kept in a same-site cookie so that a refresh does not sign you out. Streamlit
cannot set cookies itself, so a tiny component does. It obeys one numbered command at a time: a tab that never signed
in never touches the cookie, and an old tab cannot bring back a cookie that another tab removed.
"""
import base64
import json
import time
import uuid

import requests
import streamlit as st

COOKIE = "ah_session"
_KEYS = ("token", "role", "user_email")

_JS = r"""
export default function ({ data }) {
  // Dialogs and menus are drawn outside the app's own element: give them the same light or dark scheme.
  const app = document.querySelector('.stApp');
  if (app) document.documentElement.style.colorScheme = getComputedStyle(app).colorScheme;

  if (!data || !data.action || window.__ahSession === data.nonce) return;
  window.__ahSession = data.nonce;
  const secure = location.protocol === 'https:' ? '; Secure' : '';
  const value = data.action === 'set' ? encodeURIComponent(data.token) : '';
  const age = data.action === 'set' ? data.maxAge : 0;
  document.cookie = `${data.cookie}=${value}; Path=/; SameSite=Strict; Max-Age=${age}${secure}`;
}
"""
_component = st.components.v2.component("ah_session", html="<span hidden></span>", js=_JS)


def seconds_left(token: str, now: float | None = None) -> int:
    """How long a token is still valid, read from its own expiry (0 if unreadable). The backend does the real check."""
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return max(0, int(claims["exp"] - (time.time() if now is None else now)))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return 0


def _command(action: str, token: str = "") -> None:
    st.session_state["_session_command"] = {
        "cookie": COOKIE, "action": action, "token": token, "maxAge": seconds_left(token), "nonce": uuid.uuid4().hex,
    }


def defaults() -> None:
    for key in _KEYS:
        st.session_state.setdefault(key, None)


def role():
    return st.session_state.get("role") if st.session_state.get("token") else None


def sign_in(token: str, user_role: str, email: str) -> None:
    st.session_state.update(token=token, role=user_role, user_email=email)
    _command("set", token)


def sign_out() -> None:
    """Forget the person here and remove the cookie. Also drops everything fetched or typed for them."""
    keep = {"_pages", "cookie_notice_ok"}
    for key in [k for k in st.session_state if k not in keep]:
        del st.session_state[key]
    defaults()
    st.session_state["_restore_tried"] = True  # this visit's request still carries the old cookie: do not use it again
    _command("clear")


def restore() -> None:
    """After a refresh: sign the person back in from the cookie, if the backend still accepts it."""
    if st.session_state.get("token") or st.session_state.get("_restore_tried"):
        return
    st.session_state["_restore_tried"] = True
    token = st.context.cookies.get(COOKIE)
    if not token or not seconds_left(token):
        return
    from api import fetch_profile_with

    try:
        with st.spinner("Signing you back in..."):
            response = fetch_profile_with(token)
    except requests.RequestException:
        st.session_state["notice"] = "Could not reach the server to sign you back in. Refresh the page to try again."
        return
    if response.status_code == 200:
        person = response.json()
        st.session_state.update(token=token, role=person.get("role"), user_email=person.get("email"))
        st.session_state["cookie_notice_ok"] = True
    elif response.status_code == 401:
        _command("clear")  # expired, or the password was changed elsewhere


def mount() -> None:
    """Draw the invisible helper. Call once per run, before anything that can end the run."""
    with st.container(key="session_helper"):
        _component(key="session_component", data=st.session_state.get("_session_command") or {})
