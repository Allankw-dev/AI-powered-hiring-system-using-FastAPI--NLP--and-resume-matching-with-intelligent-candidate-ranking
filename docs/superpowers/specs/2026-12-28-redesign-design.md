# Redesign: look, reliability, new features

Status: approved 2026-12-28.

## Intent
A portfolio piece that real people should also be able to use. It has to look deliberate, move with purpose, and behave like a
normal website (refresh, Back, links you can share). The score bar is the one memorable element; everything else stays quiet.

## Approaches considered
| Approach | Trade-off |
|---|---|
| **Keep Streamlit 1.67, use its newer features (picked)** | Page URLs, themes, cookies and custom components are built in. Same hosting, no rewrite. Some markup is Streamlit's. |
| Rewrite the UI in React/Next.js | Full control, but a new codebase and host, and every existing page, test and legal check redone. |
| Restyle only | Fast, but refresh-signs-you-out, Back and the shared login limit stay broken. |

## What changes
**Look.** Clean bright background, white cards with a hairline border, no scenery, no soft embossed shadows. Shadows only on things that
float. Light and dark theme: follows the device, with a switch in the footer. Teal, green and amber stay; the fourth score part moves from
grey to violet, and amber gets slightly darker, because the old set failed the colour-vision and contrast checks.

**Motion.** Two staged moments: (1) home page: bars fill, then applicants slide into ranked order; (2) after applying, the score builds up
part by part. Everything else is under 200 ms and answers an action. `prefers-reduced-motion` turns all of it off.

**Candidates.** Job filters and sorting, saved jobs, a page per job with its own link, bottom menu on phones.

**Recruiters.** A board with drag and drop (waiting, shortlisted, not selected) that also works from the keyboard. Dropping on "not selected"
asks first. A decision can be undone. Charts per job: where applicants stand, spread of scores, average per part, most often missing skills.

**Reliability.** Refresh keeps you signed in; every page has an address and Back works; anonymous rate limits count per visitor and signed-in
limits per account; repeated reads within 15 seconds are reused instead of refetched.

## Constraints
- Streamlit `>=1.67,<1.68`, Render + Streamlit Cloud hosting, no new runtime dependencies.
- No migration of existing tables. New tables only (`ensure_tables` creates them).
- Sign-in cookie: only the existing 30-minute token, same-site, secure on https, removed on log out. The page's scripts can read it
  (Streamlit cannot set HttpOnly cookies); documented as an accepted risk.
- The visitor address is trusted only with a shared secret (`FRONTEND_PROXY_KEY`). Without the secret the API behaves as before.
- Saved jobs are in "Download my data" and erased with the account. Cookie and privacy policies say what is stored.
- WCAG AA contrast in both themes, visible keyboard focus, no colour-only meaning.

## Not doing
Email alerts for new jobs, longer sessions, multi-company accounts, replacing the matching engine.
