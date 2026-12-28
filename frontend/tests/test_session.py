"""Who may open what, staying signed in, and which visitor a request is for. Streamlit is stubbed.
Run from the frontend/tests folder (needs requests):  python test_session.py"""
import base64
import json
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


class Moved(Exception):
    pass


def _switch(page, query_params=None):
    raise Moved(page, query_params)


state = {}
st = types.ModuleType("streamlit")
st.session_state = state
st.secrets = {}
st.switch_page = _switch
st.components = types.SimpleNamespace(v2=types.SimpleNamespace(component=lambda *a, **k: None))
st.context = types.SimpleNamespace(cookies={}, headers={}, ip_address=None)
st.spinner = lambda *a, **k: __import__("contextlib").nullcontext()
sys.modules["streamlit"] = st

import api  # noqa: E402
import router  # noqa: E402
import session  # noqa: E402


def _token(exp) -> str:
    return "h." + base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=") + ".s"


def _reset(cookie=None):
    state.clear()
    state["_pages"] = {name: name for name in router.ROUTES}
    session.defaults()
    st.context.cookies = {session.COOKIE: cookie} if cookie else {}


def _moved_to(fn, *args):
    try:
        fn(*args)
    except Moved as e:
        return e.args
    raise AssertionError("no page change")


def test_every_menu_page_exists_and_is_allowed_for_its_role():
    for role, items in router.MENU.items():
        for name, _label in items:
            assert name in router.ROUTES and router.denied(name, role) is None
    paths = [path for path, _t, _i in router.ROUTES.values()]
    assert len(set(paths)) == len(paths)
    assert router.name_for("jobs") == "Jobs" and router.name_for("") == "Home" and router.name_for("nope") == "Home"


def test_pages_are_guarded_by_role():
    assert router.denied("Jobs", None) == "Login" and router.denied("Admin Panel", None) == "Admin Login"
    assert router.denied("Admin Panel", "candidate") == "Dashboard" and router.denied("Profile", "admin") == "Admin Panel"
    assert router.denied("Privacy Policy", None) is None


def test_after_login_people_continue_where_they_wanted_if_allowed():
    _reset()
    state.update(role="candidate", after_login=("Job", {"id": "4"}))
    assert _moved_to(router.after_login) == ("Job", {"id": "4"}) and "after_login" not in state
    state.update(role="admin", after_login=("Job", {"id": "4"}))
    assert _moved_to(router.after_login) == ("Admin Panel", None)


def test_token_lifetime_is_read_safely():
    assert session.seconds_left(_token(1000), now=400) == 600 and session.seconds_left(_token(1000), now=2000) == 0
    for bad in (None, "", "x", "a.b.c", "a.e30.c", _token("soon")):
        assert session.seconds_left(bad) == 0


def test_signing_out_forgets_everything_and_clears_the_cookie_once():
    _reset(cookie=_token(9999999999))
    session.sign_in(_token(9999999999), "candidate", "a@example.com")
    state.update(_reads={"x": 1}, export_bytes=b"private")
    session.sign_out()
    assert session.role() is None and "_reads" not in state and "export_bytes" not in state
    assert state["_session_command"]["action"] == "clear"
    session.restore()  # the request still carries the old cookie: it must not sign the person back in
    assert session.role() is None


def test_restore_accepts_only_what_the_backend_accepts():
    good = _token(9999999999)
    answers = {200: "candidate", 401: None, 503: None}
    for status, role in answers.items():
        _reset(cookie=good)
        api.fetch_profile_with = lambda token, s=status: types.SimpleNamespace(status_code=s, json=lambda: {"role": "candidate", "email": "a@example.com"})
        session.restore()
        assert session.role() == role
        assert (state.get("_session_command") or {}).get("action") == ("clear" if status == 401 else None)
    _reset(cookie=_token(1))
    api.fetch_profile_with = lambda token: (_ for _ in ()).throw(AssertionError("an expired token must not be sent"))
    session.restore()


def test_an_expired_session_goes_to_log_in_but_a_wrong_password_does_not():
    _reset()
    refused = types.SimpleNamespace(status_code=401)
    assert api._drop_expired_session(refused) is refused
    state.update(token="t", role="candidate")
    assert _moved_to(api._drop_expired_session, refused)[0] == "Login"
    assert state["token"] is None and "session has ended" in state["notice"]


def test_visitor_address_is_the_nearest_public_one():
    assert api.visitor_ip("10.0.0.5", "6.6.6.6, 8.8.8.8, 10.1.1.1") == "8.8.8.8"  # the left part can be made up
    assert api.visitor_ip("8.8.4.4", None) == "8.8.4.4"
    assert api.visitor_ip("127.0.0.1", "unknown, 192.168.1.4") is None and api.visitor_ip(None, "") is None


def test_no_visitor_header_without_the_shared_key():
    st.context.ip_address, st.secrets = "8.8.8.8", {}
    assert api._visitor_headers() == {}
    st.secrets = {"FRONTEND_PROXY_KEY": "k" * 40}
    assert api._visitor_headers() == {"X-Frontend-Key": "k" * 40, "X-Visitor-IP": "8.8.8.8"}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
