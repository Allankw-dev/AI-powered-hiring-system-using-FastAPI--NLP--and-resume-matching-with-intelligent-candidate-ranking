"""Design system for the Streamlit frontend: one stylesheet and a few small HTML components.

Every page calls ``theme.apply()`` once (app.py does it for all pages) and builds its screen from
the helpers below, so the look is defined in exactly one place.

The one distinctive element is the *score bar*: the match score is drawn as four segments whose
widths are the weights the backend really uses (45 / 25 / 20 / 10) and whose fill is how much of each
part the applicant earned. Applicants and recruiters can see why a score is what it is.

All server-provided text must go through ``safe.esc`` / ``safe.esc_stored`` before it reaches these helpers' HTML.
"""
import streamlit as st

from safe import esc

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
}

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700&family=Atkinson+Hyperlegible:wght@400;700&display=swap');

:root {
    --paper: #EEF2EE;
    --surface: #FFFFFF;
    --ink: #17231F;
    --muted: #4B5B55;
    --rule: #D3DBD5;
    --rule-strong: #A9B8AE;
    --forest: #0F4C3A;
    --forest-deep: #0A3A2C;
    --leaf: #2F7D5B;
    --sage: #6FA583;
    --mist: #DCE7DF;
    --brick: #A8372C;
    --brick-wash: #F8E7E4;
    --marigold: #E3A21A;
    --marigold-wash: #FBF0D2;
    --display: 'Bricolage Grotesque', 'Segoe UI', system-ui, sans-serif;
    --body: 'Atkinson Hyperlegible', 'Segoe UI', system-ui, sans-serif;
}

/* ───────── Base ───────── */
.stApp, [data-testid="stAppViewContainer"] { background: var(--paper) !important; color: var(--ink); font-family: var(--body); }
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp select { font-family: var(--body); }
[data-testid="stMainBlockContainer"], .block-container { max-width: 1120px; padding: 1.25rem 1.5rem 3rem; }

#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }
[data-testid="stHeader"] { background: transparent !important; height: 0 !important; min-height: 0 !important; }
/* The auto-generated page list (one entry per file in pages/) is replaced by our own top bar. */
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stSidebarNav"] { display: none !important; }

/* The chat widget lives in a zero-height iframe; hide its empty slot so it leaves no gap. */
[data-testid="stElementContainer"]:has(> iframe), [data-testid="stElementContainer"]:has(> div > iframe) { display: none; }

h1, h2, h3 { font-family: var(--display); color: var(--ink); letter-spacing: -0.015em; }
.stApp a { color: var(--forest); text-underline-offset: 3px; }
.stApp a:hover { color: var(--forest-deep); }
hr { border: 0; border-top: 1px solid var(--rule) !important; margin: 1.75rem 0; }

/* ───────── Top bar ───────── */
.st-key-topbar { border-bottom: 1px solid var(--rule-strong); padding-bottom: .35rem; margin-bottom: 2.25rem; }
.ah-brand { display: flex; align-items: center; gap: .6rem; font-family: var(--display); font-weight: 700; font-size: 1.2rem; color: var(--forest); line-height: 1; padding: .55rem 0; white-space: nowrap; }
.ah-brand svg { flex: none; }
.st-key-logout, .st-key-logout [data-testid="stButton"] { display: flex; justify-content: flex-end; width: 100%; }
.st-key-logout [data-testid^="stBaseButton-"] { min-height: 1.7rem; padding: 0; }
.ah-who { text-align: right; font-size: .82rem; line-height: 1.25; color: var(--muted); padding-top: .2rem; overflow-wrap: anywhere; }
.ah-who b { display: block; color: var(--ink); font-weight: 700; }

.st-key-topbar [data-testid="stRadioGroup"] { gap: .15rem; flex-wrap: nowrap; overflow-x: auto; margin: 0; padding-bottom: 2px; }
.st-key-topbar [data-testid="stRadioOption"] { padding: .55rem .85rem .5rem; margin: 0; border-radius: 6px 6px 0 0; cursor: pointer; white-space: nowrap; box-shadow: inset 0 -3px 0 transparent; }
.st-key-topbar [data-testid="stRadioOption"] > div > div:first-child { display: none; }
.st-key-topbar [data-testid="stRadioOption"] p { font-size: .95rem; font-weight: 400; color: var(--muted); }
.st-key-topbar [data-testid="stRadioOption"]:hover { background: var(--mist); }
.st-key-topbar [data-testid="stRadioOption"]:hover p { color: var(--ink); }
.st-key-topbar [data-testid="stRadioOption"][data-selected="true"] { box-shadow: inset 0 -3px 0 var(--forest); }
.st-key-topbar [data-testid="stRadioOption"][data-selected="true"] p { color: var(--forest); font-weight: 700; }

/* ───────── Page header ───────── */
.ah-head { margin: 0 0 1.75rem; max-width: 46rem; }
.ah-head h1 { font-size: 2.35rem; line-height: 1.1; margin: 0 0 .5rem; padding: 0; font-weight: 700; }
.ah-head p { font-size: 1.05rem; line-height: 1.55; color: var(--muted); margin: 0; }
.ah-h2 { font-family: var(--display); font-weight: 700; font-size: 1.35rem; line-height: 1.2; margin: 2rem 0 .75rem; color: var(--ink); }
.ah-note { color: var(--muted); font-size: .92rem; line-height: 1.5; max-width: 40rem; }

/* ───────── Buttons ───────── */
.stApp [data-testid^="stBaseButton-"] { border-radius: 6px; font-weight: 700; font-size: .95rem; min-height: 2.6rem; padding: .45rem 1.1rem; transition: background-color .15s, border-color .15s, color .15s; box-shadow: none; }
.stApp [data-testid="stBaseButton-primary"], .stApp [data-testid="stBaseButton-primaryFormSubmit"] { background: var(--forest); border: 1px solid var(--forest); color: #fff; }
.stApp [data-testid="stBaseButton-primary"]:hover, .stApp [data-testid="stBaseButton-primaryFormSubmit"]:hover { background: var(--forest-deep); border-color: var(--forest-deep); color: #fff; }
.stApp [data-testid="stBaseButton-secondary"], .stApp [data-testid="stBaseButton-secondaryFormSubmit"], .stApp [data-testid="stBaseButton-secondaryDownload"], .stApp [data-testid="stBaseButton-primaryDownload"] { background: var(--surface); border: 1px solid var(--rule-strong); color: var(--forest); }
.stApp [data-testid="stBaseButton-secondary"]:hover, .stApp [data-testid="stBaseButton-secondaryFormSubmit"]:hover { background: var(--mist); border-color: var(--forest); color: var(--forest-deep); }
.stApp [data-testid="stBaseButton-tertiary"] { background: transparent; border: 0; color: var(--forest); text-decoration: underline; text-underline-offset: 3px; padding-left: 0; padding-right: 0; font-weight: 400; }
.stApp [data-testid="stBaseButton-tertiary"]:hover { color: var(--forest-deep); background: transparent; }
.stApp [data-testid^="stBaseButton-"]:disabled { opacity: .5; cursor: not-allowed; }
[class*="st-key-danger"] [data-testid^="stBaseButton-"] { color: var(--brick); border-color: var(--brick); }
[class*="st-key-danger"] [data-testid^="stBaseButton-"]:hover { background: var(--brick-wash); border-color: var(--brick); color: var(--brick); }

/* ───────── Form controls ───────── */
[data-testid="stWidgetLabel"] p, .stApp label p { font-size: .92rem; font-weight: 700; color: var(--ink); }
.stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextAreaRootElement"], .stApp [data-testid="stNumberInputContainer"],
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div, .stApp [data-testid="stSelectbox"] > div > div {
    background: var(--surface) !important; border-radius: 6px !important; border: 1px solid var(--rule-strong) !important; color: var(--ink); box-shadow: none;
}
.stApp [data-testid="stTextInputRootElement"]:focus-within, .stApp [data-testid="stTextAreaRootElement"]:focus-within, .stApp [data-testid="stNumberInputContainer"]:focus-within,
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within, .stApp [data-testid="stSelectbox"] > div > div:focus-within { border-color: var(--forest) !important; box-shadow: 0 0 0 1px var(--forest) !important; }
.stApp [data-testid="stTextInputRootElement"] input, .stApp [data-testid="stTextAreaRootElement"] textarea, .stApp [data-testid="stNumberInputContainer"] input,
.stApp [data-baseweb="input"] input, .stApp [data-baseweb="textarea"] textarea { background: transparent !important; color: var(--ink); }
.stApp [data-testid="stPageLink"] a { color: var(--forest); text-decoration: underline; text-underline-offset: 3px; font-size: .95rem; }
.stApp input::placeholder, .stApp textarea::placeholder { color: #5F6F68; opacity: 1; }
[data-testid="stForm"] { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; padding: 1.25rem 1.25rem 1rem; }
[data-testid="stFileUploaderDropzone"] { background: var(--surface); border: 1px dashed var(--rule-strong); border-radius: 8px; }
[data-testid="stExpander"] details { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; }
[data-testid="stAlert"] { border-radius: 6px; }
[data-testid="stTabs"] [role="tab"] { font-weight: 700; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color: var(--forest); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: var(--forest); }
[data-testid="stCaptionContainer"] { color: var(--muted); }

/* ───────── Score bar (the signature element) ───────── */
.ah-bar { display: flex; gap: 2px; height: 14px; width: 100%; }
.ah-bar-seg { background: #DDE5DF; border-radius: 2px; overflow: hidden; position: relative; }
.ah-bar-seg i { position: absolute; inset: 0 auto 0 0; display: block; }
.ah-bar-seg.t1 i { background: #0F4C3A; }
.ah-bar-seg.t2 i { background: #2F7D5B; }
.ah-bar-seg.t3 i { background: #5E9C78; }
.ah-bar-seg.t4 i { background: #86B497; }
.ah-bar.tall { height: 22px; gap: 3px; }
.ah-bar.animate .ah-bar-seg i { animation: ah-fill .9s cubic-bezier(.2,.7,.2,1) both; }
.ah-bar.animate .ah-bar-seg:nth-child(2) i { animation-delay: .12s; }
.ah-bar.animate .ah-bar-seg:nth-child(3) i { animation-delay: .24s; }
.ah-bar.animate .ah-bar-seg:nth-child(4) i { animation-delay: .36s; }
@keyframes ah-fill { from { width: 0; } }

.ah-legend { display: grid; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: .5rem 1.25rem; margin-top: .85rem; }
.ah-legend div { font-size: .88rem; line-height: 1.35; color: var(--muted); }
.ah-legend b { display: block; font-family: var(--display); font-size: 1.35rem; color: var(--ink); line-height: 1.15; font-variant-numeric: tabular-nums; }
.ah-legend span.sw { display: inline-block; width: .7rem; height: .7rem; border-radius: 2px; margin-right: .4rem; vertical-align: -1px; }
.sw.t1 { background: #0F4C3A; } .sw.t2 { background: #2F7D5B; } .sw.t3 { background: #5E9C78; } .sw.t4 { background: #86B497; }

.ah-score { font-family: var(--display); font-weight: 700; font-size: 1.7rem; line-height: 1; color: var(--ink); font-variant-numeric: tabular-nums; }
.ah-score small { font-family: var(--body); font-weight: 400; font-size: .8rem; color: var(--muted); margin-left: .15rem; }

/* ───────── Ledger rows (lists of jobs, applications, applicants) ───────── */
.ah-list { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; margin-bottom: 1rem; }
.ah-row { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1.2fr) auto; gap: .5rem 1.5rem; align-items: center; padding: 1rem 1.15rem; border-top: 1px solid var(--rule); }
.ah-row:first-child { border-top: 0; }
.ah-row-title { font-family: var(--display); font-weight: 700; font-size: 1.1rem; line-height: 1.25; color: var(--ink); overflow-wrap: anywhere; }
.ah-row-sub { font-size: .9rem; color: var(--muted); margin-top: .15rem; overflow-wrap: anywhere; }
.ah-row-score { display: flex; align-items: center; gap: .85rem; }
.ah-row-score .ah-score { min-width: 2.4rem; text-align: right; font-size: 1.35rem; }
.ah-row-score .ah-bar { flex: 1; }
.ah-row-note { grid-column: 1 / -1; font-size: .88rem; color: var(--muted); line-height: 1.5; }
.ah-row-note b { color: var(--ink); }

/* Applicant rows built from Streamlit columns (admin review) */
[class*="st-key-cand_"] { border-bottom: 1px solid var(--rule); padding: .7rem .6rem; }
[class*="st-key-cand_"] [data-testid="stMarkdownContainer"] { padding-bottom: .4rem; }
[class*="st-key-cand_sel_"] { background: var(--mist); border-radius: 6px; border-bottom-color: transparent; }
.ah-rank { font-family: var(--display); font-weight: 700; font-size: 1.2rem; color: var(--muted); font-variant-numeric: tabular-nums; }

/* ───────── Chips ───────── */
.ah-chip { display: inline-flex; align-items: center; gap: .4rem; padding: .2rem .65rem; border-radius: 999px; font-size: .82rem; font-weight: 700; line-height: 1.3; background: #E4EAE6; color: var(--ink); white-space: nowrap; }
.ah-chip i { width: .5rem; height: .5rem; border-radius: 50%; background: #5F6F68; display: inline-block; }
.ah-chip-pending { background: var(--marigold-wash); color: #5A3C00; } .ah-chip-pending i { background: var(--marigold); }
.ah-chip-shortlisted { background: #D3E8DA; color: var(--forest-deep); } .ah-chip-shortlisted i { background: var(--forest); }
.ah-chip-rejected { background: var(--brick-wash); color: #7B2018; } .ah-chip-rejected i { background: var(--brick); }

.ah-skills { display: flex; flex-wrap: wrap; gap: .35rem; margin-top: .5rem; margin-bottom: .6rem; }
.ah-skill { font-size: .82rem; padding: .15rem .55rem; border-radius: 4px; background: var(--mist); color: var(--forest-deep); line-height: 1.35; }
.ah-skill.miss { background: transparent; border: 1px dashed var(--rule-strong); color: var(--muted); }

/* ───────── Empty state, panels, auth ───────── */
.ah-empty { background: var(--surface); border: 1px dashed var(--rule-strong); border-radius: 8px; padding: 1.75rem 1.5rem; margin-bottom: 1rem; }
.ah-empty b { display: block; font-family: var(--display); font-size: 1.2rem; margin-bottom: .3rem; }
.ah-empty p { margin: 0; color: var(--muted); max-width: 36rem; line-height: 1.5; }
.ah-panel { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; padding: 1.25rem 1.35rem; }
.ah-panel h3 { margin: 0 0 .2rem; font-size: 1.25rem; }
.ah-panel .meta { color: var(--muted); font-size: .92rem; margin-bottom: 1rem; overflow-wrap: anywhere; }
.ah-auth-head { margin-bottom: 1.25rem; }
.ah-auth-head h1 { font-size: 2rem; line-height: 1.15; margin: 0 0 .4rem; padding: 0; }
.ah-auth-head p { color: var(--muted); margin: 0; line-height: 1.5; }
.ah-avatar { width: 96px; height: 96px; border-radius: 50%; background: var(--mist); color: var(--forest); display: flex; align-items: center; justify-content: center; font-family: var(--display); font-weight: 700; font-size: 2.2rem; overflow: hidden; margin-bottom: .75rem; }
.ah-avatar img { width: 100%; height: 100%; object-fit: cover; }

/* ───────── Home page ───────── */
.ah-hero { margin-top: .5rem; }
.ah-hero h1 { font-size: clamp(2.2rem, 4.6vw, 3.4rem); line-height: 1.05; letter-spacing: -0.025em; margin: 0 0 1.1rem; padding: 0; max-width: 15ch; font-weight: 700; }
.ah-hero p { font-size: 1.15rem; line-height: 1.6; color: var(--muted); max-width: 34rem; margin: 0 0 1.5rem; }
.ah-specimen { background: var(--surface); border: 1px solid var(--rule-strong); border-radius: 8px; padding: 1.1rem 1.2rem .6rem; }
.ah-specimen-head { display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; align-items: baseline; padding-bottom: .75rem; border-bottom: 1px solid var(--rule); }
.ah-specimen-head b { font-family: var(--display); font-size: 1.1rem; }
.ah-specimen-head span { font-size: .82rem; color: var(--muted); }
.ah-spec-row { display: grid; grid-template-columns: 1.4rem minmax(0, 1fr) 2.6rem; grid-template-areas: "rank who score" ". bar bar"; gap: .15rem .75rem; align-items: baseline; padding: .85rem 0; border-top: 1px solid var(--rule); }
.ah-spec-row:first-of-type { border-top: 0; }
.ah-spec-row .ah-rank { grid-area: rank; }
.ah-spec-row .who { grid-area: who; font-weight: 700; }
.ah-spec-row .who small { display: block; font-weight: 400; color: var(--muted); font-size: .84rem; }
.ah-spec-row .ah-score { grid-area: score; text-align: right; font-size: 1.3rem; }
.ah-spec-row .ah-bar { grid-area: bar; margin-top: .45rem; }
.ah-spec-foot { font-size: .8rem; color: var(--muted); padding: .65rem 0 .5rem; border-top: 1px solid var(--rule); }

.ah-factors { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: 1.5rem 2rem; margin: 1rem 0 .5rem; }
.ah-factor { border-top: 4px solid var(--forest); padding-top: .75rem; }
.ah-factor.t2 { border-top-color: #2F7D5B; } .ah-factor.t3 { border-top-color: #5E9C78; } .ah-factor.t4 { border-top-color: #86B497; }
.ah-factor .w { font-family: var(--display); font-weight: 700; font-size: 2rem; line-height: 1; color: var(--ink); }
.ah-factor .w small { font-size: 1rem; font-weight: 500; color: var(--muted); }
.ah-factor h3 { font-size: 1.1rem; margin: .35rem 0 .3rem; }
.ah-factor p { margin: 0; font-size: .95rem; line-height: 1.55; color: var(--muted); }

.stApp ol.ah-steps { counter-reset: step; list-style: none; margin: 1rem 0 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); gap: 1.25rem 2rem; }
.ah-steps li { counter-increment: step; padding-left: 2.6rem; position: relative; }
.ah-steps li::before { content: counter(step); position: absolute; left: 0; top: -.1rem; width: 1.9rem; height: 1.9rem; border-radius: 50%; background: var(--forest); color: #fff; font-family: var(--display); font-weight: 700; display: flex; align-items: center; justify-content: center; }
.ah-steps b { display: block; font-family: var(--display); font-size: 1.05rem; margin-bottom: .15rem; }
.ah-steps span { color: var(--muted); font-size: .95rem; line-height: 1.5; }

/* ───────── Bordered containers (job cards, notices) ───────── */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-color: var(--rule); }
[class*="st-key-jobcard_"] { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; padding: 1.15rem 1.25rem 1rem; margin-bottom: 1rem; }
[class*="st-key-jobcard_"] [data-testid="stExpander"] details { border: 0; border-top: 1px solid var(--rule); border-radius: 0; background: transparent; margin-top: .5rem; }
.ah-desc { white-space: pre-line; line-height: 1.6; max-width: 46rem; color: var(--ink); }
.ah-meta { display: flex; flex-wrap: wrap; gap: .2rem 1.25rem; color: var(--muted); font-size: .92rem; margin: .15rem 0 .1rem; }

/* ───────── Legal pages and footer ───────── */
.stApp .legal-doc { max-width: 46rem; line-height: 1.7; }
.st-key-site_footer { margin-top: 3rem; border-top: 1px solid var(--rule-strong); padding-top: .5rem; }
.stApp .legal-footer { color: var(--muted); font-size: .85rem; padding: .5rem 0 2rem; }

/* ───────── Responsive ───────── */
@media (max-width: 720px) {
    [data-testid="stMainBlockContainer"], .block-container { padding: 1rem 1rem 2.5rem; }
    .ah-head h1 { font-size: 1.9rem; }
    .ah-row { grid-template-columns: 1fr; }
    .ah-who { text-align: left; }
}

/* ───────── Accessibility: visible keyboard focus and calm motion ───────── */
.stApp button:focus-visible, .stApp a:focus-visible, .stApp input:focus-visible, .stApp textarea:focus-visible,
.stApp [role="tab"]:focus-visible, .stApp [data-baseweb="select"]:focus-within,
.stApp [data-baseweb="radio"]:focus-within, .stApp [data-baseweb="checkbox"]:focus-within, .stApp label:focus-within {
    outline: 3px solid var(--forest) !important; outline-offset: 2px !important;
}
@media (prefers-reduced-motion: reduce) {
    .stApp *, .stApp *::before, .stApp *::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; }
}
</style>
"""


def apply() -> None:
    """Inject the stylesheet (call once per script run, before drawing anything)."""
    st.markdown(_CSS, unsafe_allow_html=True)


# ───────────────────────── small helpers ─────────────────────────
def _num(value):
    """A 0-100 score as a float, or None when there is no score."""
    try:
        return max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return None


def show(value) -> str:
    n = _num(value)
    return "–" if n is None else str(round(n))


def brand_html() -> str:
    mark = (
        '<svg width="26" height="20" viewBox="0 0 26 20" aria-hidden="true" focusable="false">'
        '<rect y="0" width="26" height="5" rx="1.5" fill="#0F4C3A"/>'
        '<rect y="7.5" width="18" height="5" rx="1.5" fill="#2F7D5B"/>'
        '<rect y="15" width="10" height="5" rx="1.5" fill="#86B497"/></svg>'
    )
    return f'<div class="ah-brand">{mark}<span>AI Hiring System</span></div>'


def score_bar(scores: dict, *, tall: bool = False, animate: bool = False) -> str:
    """Four segments (widths = weights), each filled by how much of that part was earned."""
    parts, label = [], []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        v = _num(scores.get(key))
        parts.append(f'<span class="ah-bar-seg t{i}" style="flex:{weight} 1 0"><i style="width:{0 if v is None else v:.0f}%"></i></span>')
        label.append(f"{name} {show(v)}")
    overall = show(scores.get("overall_score"))
    cls = "ah-bar" + (" tall" if tall else "") + (" animate" if animate else "")
    return f'<div class="{cls}" role="img" aria-label="Overall score {overall} out of 100. {esc(", ".join(label))}">{"".join(parts)}</div>'


def score_legend(scores: dict) -> str:
    """Numbers behind the bar: each part, its score, and how much it counts toward the total."""
    cells = []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        cells.append(f'<div><b>{show(scores.get(key))}</b><span class="sw t{i}"></span>{esc(name)} ({weight}%)</div>')
    return f'<div class="ah-legend">{"".join(cells)}</div>'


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


def skill_chips(items, missing: bool = False) -> str:
    from safe import esc_stored  # skills come from the backend (resume text), so always escape
    chips = "".join(f'<span class="ah-skill{" miss" if missing else ""}">{esc_stored(s)}</span>' for s in (items or []) if str(s).strip())
    return f'<div class="ah-skills">{chips}</div>' if chips else ""


# ───────────────────────── page-level components ─────────────────────────
def page_header(title: str, intro: str = "") -> None:
    intro_html = f"<p>{esc(intro)}</p>" if intro else ""
    st.markdown(f'<div class="ah-head"><h1>{esc(title)}</h1>{intro_html}</div>', unsafe_allow_html=True)


def section_title(text: str) -> None:
    st.markdown(f'<div class="ah-h2">{esc(text)}</div>', unsafe_allow_html=True)


def empty_state(title: str, body: str) -> None:
    st.markdown(f'<div class="ah-empty"><b>{esc(title)}</b><p>{esc(body)}</p></div>', unsafe_allow_html=True)


def auth_header(title: str, intro: str = "") -> None:
    intro_html = f"<p>{esc(intro)}</p>" if intro else ""
    st.markdown(f'<div class="ah-auth-head"><h1>{esc(title)}</h1>{intro_html}</div>', unsafe_allow_html=True)


# ───────────────────────── lists of applications ─────────────────────────
def fmt_date(value) -> str:
    """'2026-11-12T09:30:00' -> '12 Nov 2026' (falls back to the first 10 characters)."""
    from datetime import datetime
    text = str(value or "")
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%-d %b %Y")
    except (ValueError, TypeError):
        return text[:10]


def years(value) -> str:
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return "0"


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def application_row(app: dict, job: dict | None, *, detail: bool = False) -> str:
    """One application as a ledger row: job, score bar, status. ``detail`` adds the skills feedback."""
    from safe import esc_stored
    title = esc_stored(job["title"]) if job else f"Job #{esc(app.get('job_id', ''))}"
    company = esc_stored(job.get("company", "")) if job else ""
    when = fmt_date(app.get("applied_at"))
    sub = ", ".join(p for p in (company, f"applied {when}" if when else "") if p)
    note = ""
    if detail:
        found, missing = app.get("matched_skills") or [], app.get("missing_skills") or []
        parts = []
        if found:
            parts.append(f"<div><b>Skills found in your resume</b>{skill_chips(found)}</div>")
        if missing:
            parts.append(f"<div style=\"margin-top:.6rem\"><b>Skills the job asks for that we did not find</b>{skill_chips(missing, missing=True)}</div>")
        if parts:
            note = f'<div class="ah-row-note">{"".join(parts)}</div>'
    return (
        '<div class="ah-row">'
        f'<div><div class="ah-row-title">{title}</div><div class="ah-row-sub">{sub}</div></div>'
        f'<div class="ah-row-score"><span class="ah-score">{show(app.get("overall_score"))}<small>/100</small></span>{score_bar(app)}</div>'
        f'<div>{status_chip(app.get("status"))}</div>{note}</div>'
    )


def ledger(rows: list[str]) -> str:
    return '<div class="ah-list">' + "".join(rows) + "</div>"
