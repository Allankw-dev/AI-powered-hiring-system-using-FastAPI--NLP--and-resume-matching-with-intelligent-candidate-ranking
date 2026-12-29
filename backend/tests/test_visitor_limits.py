"""Rate limits count per person, not per server, and nobody can choose who they are counted as."""
import pytest
from pydantic import SecretStr, ValidationError

from app.core import limiter as limiter_module
from app.core.config import Settings, settings
from app.core.limiter import limiter
from tests.conftest import PASSWORD, make_user

KEY = "k" * 40


@pytest.fixture
def limits_on(monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_PROXY_KEY", SecretStr(KEY))
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.enabled = False
    limiter.reset()


def _login(client, n, **headers):
    return client.post("/auth/login", json={"email": f"p{n}@example.com", "password": "Wrong-Pass-1"}, headers=headers).status_code


def test_visitors_behind_the_frontend_each_get_their_own_login_allowance(client, limits_on):
    codes = [_login(client, n, **{"x-frontend-key": KEY, "x-visitor-ip": f"203.0.113.{n}"}) for n in range(1, 9)]
    assert codes == [401] * 8


def test_one_visitor_is_still_limited(client, limits_on):
    codes = [_login(client, n, **{"x-frontend-key": KEY, "x-visitor-ip": "203.0.113.9"}) for n in range(1, 8)]
    assert codes[:5] == [401] * 5 and codes[5:] == [429] * 2


@pytest.mark.parametrize("key", ["", "wrong", "k" * 39])
def test_a_forged_visitor_address_is_ignored_without_the_shared_key(client, limits_on, key):
    headers = [{"x-frontend-key": key, "x-visitor-ip": f"203.0.113.{n}"} for n in range(1, 8)]
    codes = [_login(client, n, **h) for n, h in enumerate(headers, start=1)]
    assert codes[5:] == [429] * 2


def test_nothing_is_trusted_when_the_key_is_not_configured(client, limits_on, monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_PROXY_KEY", SecretStr(""))
    codes = [_login(client, n, **{"x-frontend-key": "", "x-visitor-ip": f"203.0.113.{n}"}) for n in range(1, 8)]
    assert codes[5:] == [429] * 2


def test_a_malformed_visitor_address_falls_back_to_the_real_one(client, limits_on):
    codes = [_login(client, n, **{"x-frontend-key": KEY, "x-visitor-ip": f"not-an-ip-{n}"}) for n in range(1, 8)]
    assert codes[5:] == [429] * 2


def test_signed_in_people_are_counted_per_account(client, db):
    from starlette.requests import Request

    def key_for(email):
        make_user(db, email)
        token = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
        return limiter_module.rate_limit_key(Request({"type": "http", "client": ("10.0.0.1", 1), "headers": [(b"authorization", f"Bearer {token}".encode())]}))

    first, second = key_for("a@example.com"), key_for("b@example.com")
    assert first.startswith("user:") and second.startswith("user:") and first != second
    forged = Request({"type": "http", "client": ("10.0.0.1", 1), "headers": [(b"authorization", b"Bearer forged.token.here")]})
    assert limiter_module.rate_limit_key(forged) == "10.0.0.1"


def test_a_shared_key_with_odd_characters_is_refused_not_a_crash(limits_on):
    from starlette.requests import Request
    headers = [(b"x-frontend-key", b"\xe9" * 40), (b"x-visitor-ip", b"203.0.113.1")]
    assert limiter_module.client_ip(Request({"type": "http", "client": ("10.0.0.1", 1), "headers": headers})) == "10.0.0.1"


def test_a_short_shared_key_is_refused():
    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="test", SECRET_KEY="x" * 40, DATABASE_URL="sqlite://", FRONTEND_PROXY_KEY="short")
