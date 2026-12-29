"""HTML building blocks for the Streamlit frontend. The look itself is in assets/app.css.

app.py calls ``theme.apply()`` once per run; every page builds its screen from the helpers below.

The one distinctive element is the *score bar*: the match score is drawn as four segments whose
widths are the weights the backend really uses (45 / 25 / 20 / 10) and whose fill is how much of each
part the applicant earned. Applicants and recruiters can see why a score is what it is.

All server-provided text must go through ``safe.esc`` / ``safe.esc_stored`` before it reaches these helpers' HTML.
"""
import re
from pathlib import Path

import streamlit as st

from safe import esc, esc_stored, plain

STYLESHEET = Path(__file__).resolve().parent / "assets" / "app.css"

# (key in the API response, label people see, weight in the overall score)
# Keep in step with WEIGHTS in backend/app/services/ai_engine.py.
FACTORS = (
    ("semantic_score", "Text match", 45),
    ("skills_score", "Skills", 25),
    ("experience_score", "Experience", 20),
    ("verification_score", "Consistency", 10),
)

STATUS_LABELS = {
    "submitted": "Submitted",
    "pending": "In review",
    "shortlisted": "Shortlisted",
    "rejected": "Not selected",
    "withdrawn": "Withdrawn",
}


def apply() -> None:
    """Load the stylesheet (call once per script run, before drawing anything)."""
    st.html(f"<style>{STYLESHEET.read_text(encoding='utf-8')}</style>")


def html(markup: str) -> None:
    """Draw trusted markup. Anything from the server in it must already be escaped."""
    st.markdown(markup, unsafe_allow_html=True)


# ───────────────────────── small helpers ─────────────────────────
def _num(value):
    """A 0-100 score as a float, or None when there is no score."""
    try:
        return max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return None


def label(text) -> str:
    """Server text for a button or link label. Labels understand markdown, so its special characters are switched off."""
    return re.sub(r"([\\`*_\[\]{}()#+!|~$:<>-])", r"\\\1", plain(text))


def show(value) -> str:
    n = _num(value)
    return "–" if n is None else str(round(n))


def brand_html() -> str:
    mark = (
        '<svg width="28" height="22" viewBox="0 0 28 22" aria-hidden="true" focusable="false">'
        '<rect width="28" height="6" rx="2" fill="#0F7C96"/>'
        '<rect y="8" width="20" height="6" rx="2" fill="#2FA36B"/>'
        '<rect y="16" width="11" height="6" rx="2" fill="#F2B134"/></svg>'
    )
    return f'<div class="ah-brand">{mark}<span>AI Hiring System</span></div>'


def _tone(text: str) -> int:
    """A stable colour (1 to 4) for a name, so the same person or company always looks the same."""
    return 1 + sum(ord(ch) for ch in str(text or "?")) % 4


def initials(name: str) -> str:
    parts = [p for p in str(name or "").replace("-", " ").split() if p[:1].isalpha()]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def badge(name: str, *, large: bool = False) -> str:
    """Round initials badge for a person."""
    return f'<span class="ah-badge c{_tone(name)}{" lg" if large else ""}" aria-hidden="true">{esc(initials(name))}</span>'


def tile(name: str) -> str:
    """Rounded-square monogram for a company."""
    first = next((ch for ch in str(name or "") if ch.isalnum()), "?").upper()
    return f'<span class="ah-tile c{_tone(name)}" aria-hidden="true">{esc(first)}</span>'


def counting(value) -> str:
    """A score that counts up when its container is animated. Screen readers get the plain number."""
    n = _num(value)
    if n is None:
        return "–"
    return f'<span class="ah-sr">{round(n)}</span><span class="ah-count" style="--to:{round(n)}" aria-hidden="true"></span>'


def score_bar(scores: dict, *, tall: bool = False) -> str:
    """Four segments (widths = weights), each filled by how much of that part was earned."""
    parts, label = [], []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        v = _num(scores.get(key))
        parts.append(
            f'<span class="ah-bar-seg t{i}" style="flex:{weight} 1 0;--i:{i - 1}" title="{name}: {show(v)} out of 100, counts {weight}%">'
            f'<i style="width:{0 if v is None else v:.0f}%"></i></span>'
        )
        label.append(f"{name} {show(v)}")
    if all(_num(scores.get(k)) is None for k, _n, _w in FACTORS):
        text = "Not scored yet"
    else:
        text = f'Overall score {show(scores.get("overall_score"))} out of 100. {", ".join(label)}'
    return f'<div class="ah-bar{" tall" if tall else ""}" role="img" aria-label="{esc(text)}">{"".join(parts)}</div>'


def score_key() -> str:
    """A compact colour key: which hue is which part."""
    items = "".join(f'<span><i class="sw t{i}"></i>{esc(name)} {weight}%</span>' for i, (_k, name, weight) in enumerate(FACTORS, start=1))
    return f'<div class="ah-key" role="note" aria-label="Colour key">{items}</div>'


def gauges(scores: dict, *, points: bool = False) -> str:
    """One labelled gauge per part. ``points`` shows what each part adds to the total instead of its own 0-100 score."""
    rows = []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        v = _num(scores.get(key))
        earned = 0 if v is None else v * weight / 100
        value = f"+{earned:.0f}<small> of {weight} points</small>" if points else f"{show(v)}<small> / 100</small>"
        rows.append(
            f'<div class="ah-gauge-row" style="--i:{i - 1}">'
            f'<span class="name">{esc(name)}{"" if points else f"<span>counts {weight}%</span>"}</span>'
            f'<span class="val">{value}</span>'
            f'<div class="ah-gauge t{i}" role="img" aria-label="{esc(name)}: {show(v)} out of 100, adds {earned:.1f} of {weight} points">'
            f'<i style="width:{0 if v is None else v:.0f}%"></i></div></div>'
        )
    return f'<div class="ah-gauges">{"".join(rows)}</div>'


def bar_rows(rows, full: float | None = None) -> str:
    """A small horizontal bar chart. rows: (label, value, text shown at the end of the bar, extra class). Labels are escaped here.
    ``full`` is the value of a full-length bar (default: the largest value)."""
    rows = list(rows)
    longest = full or max((value for _l, value, _t, _c in rows), default=0) or 1
    return '<div class="ah-rows">' + "".join(
        f'<div class="{cls}" title="{esc_stored(name)}: {esc(text)}"><span>{esc_stored(name)}</span>'
        f'<span class="track"><i style="width:calc({value / longest:.3f} * (100% - 4.5rem))"></i><b>{esc(text)}</b></span></div>'
        for name, value, text, cls in rows
    ) + "</div>"


def status_chip(status, audience: str = "candidate") -> str:
    key = str(status or "pending").strip().lower()
    label = STATUS_LABELS.get(key, "Submitted")
    if audience == "admin" and key == "rejected":
        label = "Rejected"
    css = key if key in STATUS_LABELS and key != "submitted" else "submitted"
    return f'<span class="ah-chip ah-chip-{css}"><i></i>{esc(label)}</span>'


def chip(label: str, kind: str = "submitted") -> str:
    """A status-style chip with any label. kind: submitted (neutral), pending (amber), shortlisted (green), rejected (red)."""
    return f'<span class="ah-chip ah-chip-{kind}"><i></i>{esc(label)}</span>'


def skill_chips(items, missing: bool = False, have: bool = False) -> str:
    kind = " miss" if missing else (" have" if have else "")
    chips = "".join(f'<span class="ah-skill{kind}">{esc_stored(s)}</span>' for s in (items or []) if str(s).strip())  # resume text: always escape
    return f'<div class="ah-skills">{chips}</div>' if chips else ""


def journey(resumes: int, applications: int, answered: int) -> str:
    """Where a candidate is: upload a resume, apply, hear back. The first unfinished step is highlighted."""
    steps = [
        ("Upload resume", resumes > 0, "Done", "Add a PDF or text file"),
        ("Apply", applications > 0, "Done", "Pick a job and send your resume"),
        ("Hear back", answered > 0, "Done", "A person reviews each application"),
    ]
    current = next((i for i, (_n, done, _d, _t) in enumerate(steps) if not done), None)
    items = []
    for i, (name, done, done_text, todo_text) in enumerate(steps):
        state = "done" if done else ("now" if i == current else "")
        text = done_text if done else ("Your next step" if i == current else todo_text)
        items.append(f'<li class="{state}"><b>{name}</b><span>{text}</span></li>')
    return f'<ol class="ah-journey" aria-label="Your progress">{"".join(items)}</ol>'


# ───────────────────────── illustrations for empty pages (original, inline SVG, decorative) ─────────────────────────
_ICON_SHEET = (
    '<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg" focusable="false"><circle cx="60" cy="46" r="40" fill="#D9EEF3"/>'
    '<rect x="38" y="14" width="46" height="60" rx="7" fill="#B7D6DE"/><rect x="34" y="10" width="46" height="60" rx="7" fill="#fff"/>'
    '<rect x="42" y="22" width="30" height="5" rx="2.5" fill="#C5D4DA"/><rect x="42" y="33" width="22" height="5" rx="2.5" fill="#C5D4DA"/>'
    '<circle cx="82" cy="64" r="14" fill="#F2B134"/><path d="M82 57v14M75 64h14" stroke="#10263B" stroke-width="3.2" stroke-linecap="round"/></svg>'
)
_ICON_PLANE = (
    '<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg" focusable="false"><circle cx="60" cy="46" r="40" fill="#DDF3E7"/>'
    '<path d="M18 62c14 2 22-10 34-8" stroke="#2FA36B" stroke-width="3" fill="none" stroke-dasharray="2 7" stroke-linecap="round"/>'
    '<path d="M104 22L52 44l14 6 6 16z" fill="#0F7C96"/><path d="M104 22L66 50l6 16 8-12z" fill="#0B6A82"/></svg>'
)
_ICON_SEARCH = (
    '<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg" focusable="false"><circle cx="60" cy="46" r="40" fill="#FDF1D6"/>'
    '<rect x="26" y="20" width="52" height="8" rx="4" fill="#fff"/><rect x="26" y="34" width="40" height="8" rx="4" fill="#fff"/><rect x="26" y="48" width="46" height="8" rx="4" fill="#fff"/>'
    '<circle cx="76" cy="52" r="15" fill="#fff" fill-opacity=".7" stroke="#10263B" stroke-width="5"/><path d="M87 63l13 13" stroke="#10263B" stroke-width="6" stroke-linecap="round"/></svg>'
)
ART = {"sheet": _ICON_SHEET, "plane": _ICON_PLANE, "search": _ICON_SEARCH}


def art(name: str) -> str:
    """A decorative illustration. Hidden from screen readers; the text next to it carries the meaning."""
    svg = ART.get(name, "")
    return f'<div class="ah-art" aria-hidden="true">{svg}</div>' if svg else ""


# ───────────────────────── page-level components ─────────────────────────
def page_header(title: str, intro: str = "") -> None:
    intro_html = f"<p>{esc(intro)}</p>" if intro else ""
    html(f'<div class="ah-head"><h1>{esc(title)}</h1>{intro_html}</div>')


def section_title(text: str, note: str = "") -> None:
    html(f'<h2 class="ah-h2">{esc(text)}</h2>' + (f'<p class="ah-note">{esc(note)}</p>' if note else ""))


def empty_state(title: str, body: str, illustration: str = "") -> None:
    html(f'<div class="ah-empty">{art(illustration)}<div><b>{esc(title)}</b><p>{esc(body)}</p></div></div>')


def auth_header(title: str, intro: str = "") -> None:
    intro_html = f"<p>{esc(intro)}</p>" if intro else ""
    html(f'<div class="ah-auth-head"><h1>{esc(title)}</h1>{intro_html}</div>')


def auth_aside(headline: str, body: str) -> None:
    """The coloured panel beside the sign-in and sign-up forms (hidden on phones so the form comes first)."""
    example = {"overall_score": 82, "semantic_score": 80, "skills_score": 100, "experience_score": 75, "verification_score": 70}
    with st.container(key="auth_aside"):
        html(
            f'<div class="ah-aside"><h2>{esc(headline)}</h2><p>{esc(body)}</p>'
            f'<div class="mini"><span>Example score, made-up applicant</span>{score_bar(example)}</div></div>'
        )


def match_chip(score) -> str:
    return f'<span class="ah-chip ah-chip-match"><i></i>Match {show(score)}</span>'


def timeline(steps: list[dict]) -> str:
    """Where an application has been: each step with its date, and a 'waiting' step while no decision has been made."""
    labels = {"submitted": "Submitted", "shortlisted": "Shortlisted", "rejected": "Not selected", "reopened": "Back in review", "withdrawn": "Withdrawn"}
    tone = {"shortlisted": "good", "rejected": "bad"}
    items = []
    for step in steps or []:
        kind = str(step.get("kind", ""))
        when = fmt_date(step.get("at"))
        items.append(f'<li class="{tone.get(kind, "")}"><i></i><b>{esc(labels.get(kind, kind.title()))}</b>{esc(when)}</li>')
    if steps and str(steps[-1].get("kind", "")) in ("submitted", "reopened"):
        items.append('<li class="wait"><i></i><b>Waiting for a decision</b></li>')
    return f'<ol class="ah-timeline" aria-label="Application timeline">{"".join(items)}</ol>' if items else ""


# ───────────────────────── lists of applications ─────────────────────────
def fmt_date(value) -> str:
    """'2026-11-12T09:30:00' -> '12 Nov 2026' (falls back to the first 10 characters)."""
    from datetime import datetime
    text = str(value or "")
    try:
        day = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return text[:10]
    return f"{day.day} {day:%b %Y}"


def years(value) -> str:
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return "0"


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def application_row(app: dict, job: dict | None, *, detail: bool = False) -> str:
    """One application: company tile, job, status, score bar. ``detail`` adds the skills feedback and the timeline."""
    title = esc_stored(job["title"]) if job else f"Job #{esc(app.get('job_id', ''))}"
    company_name = job.get("company", "") if job else ""
    company = esc_stored(company_name)
    when = fmt_date(app.get("applied_at"))
    sub = ", ".join(p for p in (company, f"applied {when}" if when else "") if p)
    note = ""
    if detail:
        found, missing = app.get("matched_skills") or [], app.get("missing_skills") or []
        parts = []
        if found:
            parts.append(f"<div><b>Skills found in your resume</b>{skill_chips(found, have=True)}</div>")
        if missing:
            parts.append(f"<div><b>Skills the job asks for that we did not find</b>{skill_chips(missing, missing=True)}</div>")
        if parts:
            note = f'<div class="ah-card-note">{"".join(parts)}</div>'
        note += timeline(app.get("timeline"))
    return (
        f'<div class="ah-card-head">{tile(company_name or title)}'
        f'<div class="grow"><div class="ah-row-title">{title}</div><div class="ah-row-sub">{sub}</div></div>'
        f'{status_chip(app.get("status"))}</div>'
        f'<div class="ah-score-line"><span class="ah-score">{show(app.get("overall_score"))}<small>/100</small></span>{score_bar(app)}</div>'
        f'{note}'
    )


def cards(rows: list[str]) -> str:
    return '<div class="ah-cards">' + "".join(f'<div class="ah-card">{row}</div>' for row in rows) + "</div>"
