# Upgrade notes

## Busy-server fix and faster recommendations

Nothing to do before deploying: no new settings and no database change.

- **The API no longer locks up when many people use it at once.** Requests waiting for a database connection used to occupy every worker thread, so the requests holding the connections could not finish and everything failed after 30 seconds. They now wait without occupying a thread. After 15 seconds the answer is a 503, "The site is very busy".
- **Recommendations are about 30 times faster** (200 jobs: 549 ms before, 18 ms after, on a development computer). Scores do not change.
- **New:** `python -m scripts.load_test` (see the README).

## Redesign release: new look, saved jobs, hiring board

**Before deploying**
1. Make one random key: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Set it as `FRONTEND_PROXY_KEY` on Render **and** as `FRONTEND_PROXY_KEY = "..."` in the Streamlit secrets. Without it everything works, but all visitors share one login limit, as before.
2. No manual database step: the API creates the new `saved_jobs` table on start-up. Existing tables are not altered.
3. Deploy the API first, then the website (the website calls the new endpoints).
4. The cookie and privacy policies changed (`LEGAL_VERSION` 2026-12-28). Read them, and tell existing account holders, as the privacy policy promises.

**What people will notice**
| Change | Effect |
|---|---|
| Look | New design with light and dark mode, a bottom menu on phones, and a score that is built up part by part after applying. |
| Addresses | Every page has its own address. Refresh keeps you signed in, Back works, and jobs can be shared by link. |
| Candidates | Search and filter jobs, save jobs, a page per job. |
| Recruiters | A drag-and-drop board, charts per job, and "Undo decision". |

**API changes:** new `GET /jobs/saved`, `PUT` and `DELETE /jobs/{id}/save`, `POST /admin/applications/{id}/reopen`. `GET /jobs/recommended` accepts `limit` up to 200. The data export has a new `saved_jobs` list.

**Code:** `frontend/pages/` is now `frontend/views/`, because Streamlit treats a folder called `pages` as its own menu.

## Dependency lock and weekly check

**Before deploying (important: do this at the same time as merging)**
1. On Render, change the **build command** to `pip install --require-hashes -r requirements.lock` (root directory stays `backend`) and set `PYTHON_VERSION` to a 3.12 release. Then use *Manual Deploy, Clear build cache & deploy*.
2. Nothing changes in the app or the database.

**Why:** a new release of a library the app depends on only indirectly (`opentelemetry-api` 1.46.0) broke FastAPI and made every request return a 500. Pinning every library to a tested version, and testing the newest ones weekly, keeps that from taking the site down.

**New checks:** `python -m scripts.check_lock`, `python -m scripts.smoke_boot`, a lock test in the suite, a weekly GitHub workflow, and a manual "Update dependency lock" workflow.

## Legal & privacy release (read COMPLIANCE.md first)

**Before deploying**
1. Set `CONTACT_EMAIL` and `API_PUBLIC_URL` on Render, and `CONTACT_EMAIL` in the Streamlit secrets.
2. No manual database step: on start-up the API **creates the two new tables** (`consent_records`, `email_optouts`) by itself and, on Postgres, turns row-level security on for them. Existing tables are never altered.
3. Have the texts in `/legal` reviewed by a lawyer.

**What users will notice**
| Change | Effect |
|---|---|
| Sign-up | Two required, unticked boxes: Terms + Privacy, and "I am 18 or older". Existing accounts are not asked again (see COMPLIANCE.md). |
| Footer on every page | Privacy Policy, Terms of Service, Cookie Policy, Refund Policy, Contact. |
| Cookie notice | A short information bar on first visit. |
| Profile | New **Privacy & data**: download my data, delete my account. |
| Emails to candidates | Unsubscribe link in the footer; recruiters cannot email unsubscribed candidates. |
| Home page | Unsupported statistics and claims replaced with checkable facts; Streamlit's own page list in the sidebar is hidden. |
| Chat bubble | Fake notification dot removed; states it is an AI and not to share personal details. |

**API changes:** `POST /auth/signup` now requires `accepted_terms: true` and `confirm_adult: true`. New: `GET /users/me/export`, `DELETE /users/me`, `POST /unsubscribe/{token}`.

---

# Previous release notes

## Security hardening release (read SECURITY_AUDIT.md first)

**Before deploying**
1. Rotate every credential that was ever committed (database passwords, `SECRET_KEY`, API keys) and clean git history. Steps are in SECURITY_AUDIT.md section 1.
2. `SECRET_KEY` must now be **at least 32 characters** in production, or the API refuses to start. Run `python -m scripts.check_env` with your production variables first.
3. Render start command: add `--no-server-header`.
4. Supabase: run `python -m scripts.enable_rls --apply` once.

**What users will notice**
| Change | Effect |
|---|---|
| Tokens are bound to the password | Everyone is signed out once after the deploy. Changing or resetting a password signs out all other devices. |
| Argon2id passwords | Nothing to do. Old bcrypt hashes keep working and are upgraded on that user's next login. |
| Login lock-out | 5 wrong passwords from one IP for one account = 15 minute lock for that IP. (Configurable.) |
| CORS default | Only `FRONTEND_URL` may call the API from a browser. If the chat bubble breaks, set `CORS_ORIGINS` to the exact Streamlit URL. |
| `/docs` | Off in production. Set `ENABLE_DOCS=true` to bring it back. |
| Names, job text, email subjects | HTML and control characters are stripped on input. |
| Profile picture | `GET /users/me/picture` (own picture only). `profile_picture` (a server path) is no longer returned; `has_profile_picture` is. |

No database migration is required.

---

# Previous release notes

## Do these BEFORE deploying

1. **Rotate the leaked database passwords.** The Render Postgres URL (commits `0d8eb7f`, `83c7722`) and the Supabase URL (`a0c8204`, `c8a8031`) are still in git history. Reset the Supabase DB password (Project Settings → Database) and update `DATABASE_URL` on Render; delete the old Render database if unused.
2. **Set these environment variables on Render** (the app now refuses to start without the first two):
   - `SECRET_KEY` — long random value
   - `DATABASE_URL`
   - Email, one of: `RESEND_API_KEY` (+ `EMAIL_FROM`) **or** `ADMIN_EMAIL` + `ADMIN_EMAIL_PASSWORD`. Render's free tier is believed to block SMTP ports, so Resend (HTTPS) is the safer choice. Admin 2FA codes are emailed, so without working email admins cannot sign in.
   - Chat: `ANTHROPIC_API_KEY` and/or `GEMINI_API_KEY`
3. Confirm your admin account exists with role `admin` (it does if you could use the admin panel before). If not: `python -m scripts.manage_admin promote you@example.com`.
4. Streamlit secret `API_URL` must be your Render URL (the chat bubble now uses it instead of a hardcoded address).

## Behaviour changes

| Change | Effect |
|---|---|
| Admin password login removed | Admins must use the **Admin 2FA** page; the normal login page now points them there |
| Signup never creates admins | Use `scripts/manage_admin.py` |
| Reset tokens hashed | Reset links issued before the deploy stop working (they only last 1 hour) |
| `sex` no longer collected | Column kept (no migration); old clients may still send it, it is ignored |
| Duplicate resumes | Blocked per user only; reuse on another account is flagged, not blocked |
| Jobs with applications | `DELETE /jobs/{id}` returns 409 instead of a 500 |
| Scores | Text similarity is rescaled (`SIMILARITY_FULL_MATCH` in `ai_engine.py`), so overall scores are higher than before; ranking order is unchanged. Old applications keep their old scores until you call `POST /admin/jobs/{id}/rescore` |
| CORS | Still `*` by default (the chat bubble calls the API from the browser) but no credentials; restrict with `CORS_ORIGINS` |

No database migration is required.

## If admin login breaks after deploy
Set `OTP_DELIVERY=log` temporarily: the code appears in the Render logs. Fix email, then remove it.

## Optional: scrub git history
After rotating passwords, history cleanup is optional hygiene:
`pip install git-filter-repo` → `git filter-repo --replace-text secrets.txt` → `git push --force`. Forks keep their copies, which is why rotation is the real fix.
