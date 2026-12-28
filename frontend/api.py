import ipaddress
import time
from urllib.parse import urlsplit

import requests
import streamlit as st

import router
import session


def _secret(name: str, default: str = "") -> str:
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:  # no secrets file (local development)
        return default


API_BASE_URL = str(_secret("API_URL", "http://localhost:8000")).rstrip("/")
REQUEST_TIMEOUT = 60

# Passwords and login tokens must never travel over plain http to a remote server.
_api_host = urlsplit(API_BASE_URL).hostname
if urlsplit(API_BASE_URL).scheme != "https" and _api_host not in ("localhost", "127.0.0.1", "::1"):
    st.error("API_URL must start with https:// (it is set in the Streamlit secrets).")
    st.stop()


READ_SECONDS = 15  # how long a repeated read is answered from memory instead of asking the server again


def _drop_expired_session(response):
    """If the backend says our token is no longer valid, forget it and go to the login page
    instead of showing a pile of 'could not load' errors. (A wrong password on the login
    page is also a 401, but there is no token yet in that case, so nothing happens here.)"""
    if response.status_code == 401 and st.session_state.get("token"):
        session.sign_out()
        st.session_state["notice"] = "Your session has ended. Log in again to continue."
        router.go("Login")
    return response


def visitor_ip(connection_ip, forwarded_for) -> str | None:
    """The visitor's public address. Behind a proxy the connection is the proxy's, so read the entry nearest to us that
    is a public address; anything further left could have been made up by the visitor."""
    nearest_first = [p.strip() for p in reversed((forwarded_for or "").split(","))]
    for candidate in [*nearest_first, connection_ip or ""]:
        try:
            if ipaddress.ip_address(candidate).is_global:
                return candidate
        except ValueError:
            continue
    return None


def _visitor_headers() -> dict:
    """Tells the backend which visitor this request is for, so login limits count per person and not for the whole site.
    The backend believes it only because of the key both sides share."""
    key = str(_secret("FRONTEND_PROXY_KEY") or "")
    ip = visitor_ip(st.context.ip_address, st.context.headers.get("X-Forwarded-For")) if key else None
    return {"X-Frontend-Key": key, "X-Visitor-IP": ip} if ip else {}


class _Http:
    """requests.get/post/put/delete plus the expired-session check.

    Each visitor has their own connection (kept open, so most calls skip the slow https handshake) and their own
    short memory of reads. Nothing is shared between visitors. Any change empties the memory."""

    def request(self, method, url, **kwargs):
        client = st.session_state.get("_client")
        if client is None:
            client = st.session_state["_client"] = requests.Session()
        kwargs["headers"] = {**_visitor_headers(), **(kwargs.get("headers") or {})}
        return _drop_expired_session(client.request(method, url, **kwargs))

    def get(self, url, *, fresh=False, **kwargs):
        reads = st.session_state.setdefault("_reads", {})
        key = (url, tuple(sorted((kwargs.get("params") or {}).items())), st.session_state.get("token"))
        saved = reads.get(key)
        if saved and not fresh and time.monotonic() - saved[0] < READ_SECONDS:
            return saved[1]
        response = self.request("GET", url, **kwargs)
        if response.status_code == 200 and not fresh:
            reads[key] = (time.monotonic(), response)
        return response

    def _change(self, method, url, **kwargs):
        st.session_state["_reads"] = {}
        return self.request(method, url, **kwargs)

    def post(self, url, **kwargs):
        return self._change("POST", url, **kwargs)

    def put(self, url, **kwargs):
        return self._change("PUT", url, **kwargs)

    def delete(self, url, **kwargs):
        return self._change("DELETE", url, **kwargs)


_http = _Http()


# ------------------------------
# ERROR MESSAGES
# ------------------------------
def error_message(response, default="Something went wrong."):
    """Readable error text from a backend response (handles FastAPI 422 lists too)."""
    try:
        detail = response.json().get("detail", default)
    except Exception:
        return default
    if isinstance(detail, list):
        parts = []
        for item in detail:
            msg = item.get("msg", "") if isinstance(item, dict) else str(item)
            parts.append(msg.replace("Value error, ", ""))
        return "; ".join(p for p in parts if p) or default
    return str(detail)


# ------------------------------
# AUTH HEADERS
# ------------------------------
def get_headers():
    token = st.session_state.get("token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


# ------------------------------
# AUTH ROUTES
# ------------------------------
def sign_up(full_name, email, password, accepted_terms=False, confirm_adult=False):
    return _http.post(
        f"{API_BASE_URL}/auth/signup",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "accepted_terms": bool(accepted_terms),
            "confirm_adult": bool(confirm_adult),
        },
        timeout=REQUEST_TIMEOUT
    )


def login(email, password):
    return _http.post(
        f"{API_BASE_URL}/auth/login",
        json={
            "email": email,
            "password": password
        },
        timeout=REQUEST_TIMEOUT
    )


def admin_request_otp(email, password):
    return _http.post(
        f"{API_BASE_URL}/auth/admin/request-otp",
        json={
            "email": email,
            "password": password
        },
        timeout=REQUEST_TIMEOUT
    )


def admin_verify_otp(email, otp_code):
    return _http.post(
        f"{API_BASE_URL}/auth/admin/verify-otp",
        json={
            "email": email,
            "otp_code": otp_code
        },
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# JOB ROUTES
# ------------------------------
def list_jobs():
    return _http.get(
        f"{API_BASE_URL}/jobs/",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def get_job(job_id):
    return _http.get(
        f"{API_BASE_URL}/jobs/{job_id}",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def create_job(title, company, description, required_skills, min_experience):
    return _http.post(
        f"{API_BASE_URL}/jobs/",
        headers=get_headers(),
        json={
            "title": title,
            "company": company,
            "description": description,
            "required_skills": required_skills,
            "min_experience": min_experience
        },
        timeout=REQUEST_TIMEOUT
    )


def update_job(job_id, title, company, description, required_skills, min_experience):
    return _http.put(
        f"{API_BASE_URL}/jobs/{job_id}",
        headers=get_headers(),
        json={
            "title": title,
            "company": company,
            "description": description,
            "required_skills": required_skills,
            "min_experience": min_experience
        },
        timeout=REQUEST_TIMEOUT
    )


def delete_job(job_id):
    return _http.delete(
        f"{API_BASE_URL}/jobs/{job_id}",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# RESUME ROUTES
# ------------------------------
def upload_resume(file):
    return _http.post(
        f"{API_BASE_URL}/resumes/upload",
        headers=get_headers(),
        files={"file": (file.name, file, file.type)},
        timeout=REQUEST_TIMEOUT
    )


def my_resumes():
    return _http.get(
        f"{API_BASE_URL}/resumes/my",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def delete_resume(resume_id):
    return _http.delete(
        f"{API_BASE_URL}/resumes/{resume_id}",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# APPLICATION ROUTES
# ------------------------------
def apply_to_job(job_id, resume_id):
    return _http.post(
        f"{API_BASE_URL}/applications/",
        headers=get_headers(),
        json={
            "job_id": job_id,
            "resume_id": resume_id
        },
        timeout=REQUEST_TIMEOUT
    )


def my_applications():
    return _http.get(
        f"{API_BASE_URL}/applications/my",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# ADMIN ROUTES
# ------------------------------
def top_candidates(job_id=None, limit=20):
    params = {"limit": limit}
    if job_id is not None:
        params["job_id"] = job_id
    return _http.get(
        f"{API_BASE_URL}/admin/top-candidates",
        headers=get_headers(),
        params=params,
        timeout=REQUEST_TIMEOUT
    )


def rescore_job(job_id):
    """Re-run matching for every application to a job (after editing the job)."""
    return _http.post(
        f"{API_BASE_URL}/admin/jobs/{job_id}/rescore",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def shortlist_candidate(application_id):
    return _http.post(
        f"{API_BASE_URL}/admin/applications/{application_id}/shortlist",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def reject_candidate(application_id):
    return _http.post(
        f"{API_BASE_URL}/admin/applications/{application_id}/reject",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def send_candidate_email(application_id, subject, message_body):
    return _http.post(
        f"{API_BASE_URL}/admin/send-email",
        headers=get_headers(),
        json={
            "application_id": application_id,
            "subject": subject,
            "message_body": message_body
        },
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# PROFILE ROUTES
# ------------------------------
def get_my_profile():
    return _http.get(
        f"{API_BASE_URL}/users/me",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def fetch_profile_with(token):
    """Is this token still good, and whose is it? Used before anybody is signed in, so it skips the expired-session check."""
    return requests.get(f"{API_BASE_URL}/users/me", headers={**_visitor_headers(), "Authorization": f"Bearer {token}"}, timeout=REQUEST_TIMEOUT)


def update_my_profile(full_name, email):
    return _http.put(
        f"{API_BASE_URL}/users/me",
        headers=get_headers(),
        json={
            "full_name": full_name,
            "email": email
        },
        timeout=REQUEST_TIMEOUT
    )


def export_my_data():
    return _http.get(f"{API_BASE_URL}/users/me/export", headers=get_headers(), fresh=True, timeout=REQUEST_TIMEOUT)


def delete_my_account(password):
    return _http.delete(
        f"{API_BASE_URL}/users/me",
        json={"password": password},
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT,
    )


def get_my_picture():
    return _http.get(
        f"{API_BASE_URL}/users/me/picture",
        headers=get_headers(),
        timeout=REQUEST_TIMEOUT
    )


def upload_profile_picture(file):
    return _http.post(
        f"{API_BASE_URL}/users/me/upload-picture",
        headers=get_headers(),
        files={"file": (file.name, file, file.type)},
        timeout=REQUEST_TIMEOUT
    )


# ------------------------------
# PASSWORD RESET ROUTES
# ------------------------------
def forgot_password(email):
    return _http.post(
        f"{API_BASE_URL}/password/forgot",
        json={"email": email},
        timeout=REQUEST_TIMEOUT
    )


def reset_password(token, new_password):
    return _http.post(
        f"{API_BASE_URL}/password/reset",
        json={
            "token": token,
            "new_password": new_password
        },
        timeout=REQUEST_TIMEOUT
    )


def recommended_jobs(resume_id=None, limit=5):
    """Open jobs that fit one of the caller's resumes best (not yet applied for with it)."""
    params = {"limit": limit}
    if resume_id is not None:
        params["resume_id"] = resume_id
    return _http.get(f"{API_BASE_URL}/jobs/recommended", headers=get_headers(), params=params, timeout=REQUEST_TIMEOUT)


def withdraw_application(application_id):
    return _http.post(f"{API_BASE_URL}/applications/{application_id}/withdraw", headers=get_headers(), timeout=REQUEST_TIMEOUT)


def list_notes(application_id):
    return _http.get(f"{API_BASE_URL}/admin/applications/{application_id}/notes", headers=get_headers(), timeout=REQUEST_TIMEOUT)


def add_note(application_id, note, tags=""):
    return _http.post(
        f"{API_BASE_URL}/admin/applications/{application_id}/notes",
        headers=get_headers(), json={"note": note, "tags": tags}, timeout=REQUEST_TIMEOUT,
    )


def delete_note(note_id):
    return _http.delete(f"{API_BASE_URL}/admin/notes/{note_id}", headers=get_headers(), timeout=REQUEST_TIMEOUT)


# ------------------------------
# SAVED JOBS, UNDOING A DECISION
# ------------------------------
def saved_jobs():
    return _http.get(f"{API_BASE_URL}/jobs/saved", headers=get_headers(), timeout=REQUEST_TIMEOUT)


def set_job_saved(job_id, saved: bool):
    send = _http.put if saved else _http.delete
    return send(f"{API_BASE_URL}/jobs/{job_id}/save", headers=get_headers(), timeout=REQUEST_TIMEOUT)


def reopen_application(application_id):
    return _http.post(f"{API_BASE_URL}/admin/applications/{application_id}/reopen", headers=get_headers(), timeout=REQUEST_TIMEOUT)
