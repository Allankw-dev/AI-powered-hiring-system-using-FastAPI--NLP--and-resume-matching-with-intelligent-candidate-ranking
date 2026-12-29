import asyncio
from weakref import WeakKeyDictionary

import anyio
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.database import MAX_CONNECTIONS, SessionLocal
from app.core.security import decode_token, password_fingerprint_matches
from app.models.user import User

security = HTTPBearer()

_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


DB_WAIT_SECONDS = 15
_places: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()


async def get_db():
    """A database session, handed out only when a connection is free.

    A request that has to wait does so here, without occupying a worker thread. If it waited for the connection inside a
    thread, waiting requests could take every thread, and the requests holding the connections could never finish:
    the whole site stood still until the wait timed out (see tests/test_busy_server.py and scripts/load_test.py)."""
    places = _places.setdefault(asyncio.get_running_loop(), asyncio.Semaphore(MAX_CONNECTIONS))
    try:
        async with asyncio.timeout(DB_WAIT_SECONDS):
            await places.acquire()
    except TimeoutError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The site is very busy. Please try again in a moment.",
                            headers={"Retry-After": "10"}) from None
    try:
        db = SessionLocal()
        try:
            yield db
        finally:
            with anyio.CancelScope(shield=True):  # give the connection back even if the visitor has gone away
                await run_in_threadpool(db.close)  # also rolls back anything not committed
    finally:
        places.release()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", headers=_UNAUTHORIZED)

    user_id = payload.get("user_id")
    if not isinstance(user_id, int):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token payload", headers=_UNAUTHORIZED)

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive", headers=_UNAUTHORIZED)

    # A token is only valid for the password it was issued under: changing or
    # resetting the password signs out every older session.
    if not password_fingerprint_matches(payload.get("pwv"), user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.", headers=_UNAUTHORIZED)
    return user


def require_admin(current_user: User = Depends(get_current_user)):
    """The role is read from the database on every request, never trusted from the token."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user
