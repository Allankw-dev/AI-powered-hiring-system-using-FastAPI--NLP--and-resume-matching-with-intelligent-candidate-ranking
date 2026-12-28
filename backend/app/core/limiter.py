"""One shared rate limiter for the whole app.

Who a request is counted against:
  * signed in: the account. Everybody's requests reach us through the Streamlit server, so counting by address
    would make all signed-in people share one allowance.
  * not signed in: the visitor's address (see client_ip).

Behind a reverse proxy (Render, Cloudflare...) the socket peer is the proxy, so
every visitor would share one rate-limit bucket. We read X-Forwarded-For
instead, but only trust the entry added by *our* proxies (counted from the
right) because anything further left can be spoofed by the client.

Our own frontend may also say which visitor it is acting for (X-Visitor-IP). That is believed only when the request
carries the secret both sides share (FRONTEND_PROXY_KEY); otherwise anybody could pick a new address per request.
"""
import hmac
import ipaddress

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.security import decode_token


def _visitor_from_frontend(request: Request) -> str | None:
    expected = settings.FRONTEND_PROXY_KEY.get_secret_value()
    given = request.headers.get("x-frontend-key", "")
    if not expected or not given or not hmac.compare_digest(given.encode(), expected.encode()):
        return None
    try:
        return str(ipaddress.ip_address(request.headers.get("x-visitor-ip", "").strip()))
    except ValueError:
        return None


def client_ip(request: Request) -> str:
    visitor = _visitor_from_frontend(request)
    if visitor:
        return visitor
    hops = settings.TRUSTED_PROXY_HOPS
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and hops > 0:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
    return get_remote_address(request)


def rate_limit_key(request: Request) -> str:
    """The account for a correctly signed login token, otherwise the visitor's address."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and token:
        user_id = (decode_token(token) or {}).get("user_id")
        if isinstance(user_id, int):
            return f"user:{user_id}"
    return client_ip(request)


limiter = Limiter(key_func=rate_limit_key, default_limits=["120/minute"])
