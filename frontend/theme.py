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
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,400..800&family=Atkinson+Hyperlegible:wght@400;700&display=swap');

:root {
    --ink: #10263B;
    --muted: #465B6C;
    --mist: #EEF3F5;
    --surface: #FFFFFF;
    --rule: #D5E0E4;
    --rule-strong: #9DB2BB;
    --track: #DCE5E9;
    --lagoon: #0F7C96;
    --lagoon-deep: #0B6A82;
    --lagoon-deeper: #0A5568;
    --lagoon-wash: #D9EEF3;
    --leaf: #2FA36B;
    --leaf-deep: #17653D;
    --leaf-wash: #DDF3E7;
    --marigold: #F2B134;
    --marigold-deep: #6B4500;
    --marigold-wash: #FDF1D6;
    --slate: #6B7F94;
    --slate-deep: #33465A;
    --slate-wash: #E3E9EE;
    --brick: #B3261E;
    --brick-wash: #FBE9E7;
    --display: 'Bricolage Grotesque', 'Segoe UI', system-ui, sans-serif;
    --body: 'Atkinson Hyperlegible', 'Segoe UI', system-ui, sans-serif;
    --r-panel: 20px;
    --r-card: 12px;
    --r-control: 8px;
}

/* ───────── Base ───────── */
.stApp, [data-testid="stAppViewContainer"] { background: var(--mist) !important; color: var(--ink); font-family: var(--body); }
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp select { font-family: var(--body); }
[data-testid="stMainBlockContainer"], .block-container { max-width: 1160px; padding: 1.1rem 1.5rem 3rem; }

#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }
[data-testid="stHeader"] { background: transparent !important; height: 0 !important; min-height: 0 !important; }
/* The auto-generated page list (one entry per file in pages/) is replaced by our own top bar. */
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stSidebarNav"] { display: none !important; }
/* Streamlit puts a link icon next to every heading; ours are not link targets. */
[data-testid="stHeaderActionElements"] { display: none !important; }
/* The chat widget lives in a zero-height iframe; hide its empty slot so it leaves no gap. */
[data-testid="stElementContainer"]:has(> iframe), [data-testid="stElementContainer"]:has(> div > iframe) { display: none; }

h1, h2, h3 { font-family: var(--display); color: var(--ink); letter-spacing: -0.02em; }
.stApp a { color: var(--lagoon-deep); text-underline-offset: 3px; }
.stApp a:hover { color: var(--lagoon-deeper); }
hr { border: 0; border-top: 1px solid var(--rule) !important; margin: 1.75rem 0; }

/* ───────── Top bar ───────── */
.st-key-topbar { padding-bottom: .5rem; margin-bottom: 1.75rem; }
.ah-brand { display: flex; align-items: center; gap: .6rem; font-family: var(--display); font-weight: 800; font-size: 1.25rem; letter-spacing: -0.02em; color: var(--ink); line-height: 1; padding: .55rem 0; white-space: nowrap; }
.ah-brand svg { flex: none; }
.st-key-logout, .st-key-logout [data-testid="stButton"] { display: flex; justify-content: flex-end; width: 100%; }
.st-key-logout [data-testid^="stBaseButton-"] { min-height: 1.7rem; padding: 0; }
.ah-who { text-align: right; font-size: .82rem; line-height: 1.25; color: var(--muted); padding-top: .2rem; overflow-wrap: anywhere; }
.ah-who b { display: block; color: var(--ink); font-weight: 700; }

.st-key-topbar [data-testid="stRadioGroup"] { gap: .25rem; flex-wrap: nowrap; overflow-x: auto; margin: 0; padding: 3px; }
.st-key-topbar [data-testid="stRadioOption"] { padding: .5rem .95rem; margin: 0; border-radius: 999px; cursor: pointer; white-space: nowrap; transition: background-color .15s; }
.st-key-topbar [data-testid="stRadioOption"] > div > div:first-child { display: none; }
.st-key-topbar [data-testid="stRadioOption"] p { font-size: .95rem; font-weight: 400; color: var(--muted); }
.st-key-topbar [data-testid="stRadioOption"]:hover { background: #DFE9ED; }
.st-key-topbar [data-testid="stRadioOption"]:hover p { color: var(--ink); }
.st-key-topbar [data-testid="stRadioOption"][data-selected="true"] { background: var(--ink); }
.st-key-topbar [data-testid="stRadioOption"][data-selected="true"] p { color: #fff; font-weight: 700; }

/* ───────── Headings ───────── */
.ah-head { margin: 0 0 1.75rem; max-width: 46rem; }
.ah-head h1 { font-size: clamp(2.1rem, 4.2vw, 3rem); line-height: 1.05; margin: 0 0 .55rem; padding: 0; font-weight: 800; font-variation-settings: "wdth" 88; letter-spacing: -0.03em; }
.ah-head p { font-size: 1.08rem; line-height: 1.55; color: var(--muted); margin: 0; }
.ah-h2 { font-family: var(--display); font-weight: 800; font-variation-settings: "wdth" 90; font-size: 1.5rem; line-height: 1.15; letter-spacing: -0.02em; margin: 2.25rem 0 .75rem; color: var(--ink); }
.ah-note { color: var(--muted); font-size: .95rem; line-height: 1.55; max-width: 40rem; }

/* ───────── Buttons ───────── */
.stApp [data-testid^="stBaseButton-"] { border-radius: var(--r-control); font-weight: 700; font-size: .95rem; min-height: 2.7rem; padding: .45rem 1.15rem; transition: background-color .15s, border-color .15s, color .15s; box-shadow: none; }
.stApp [data-testid="stBaseButton-primary"], .stApp [data-testid="stBaseButton-primaryFormSubmit"] { background: var(--lagoon-deep); border: 1px solid var(--lagoon-deep); color: #fff; }
.stApp [data-testid="stBaseButton-primary"]:hover, .stApp [data-testid="stBaseButton-primaryFormSubmit"]:hover { background: var(--lagoon-deeper); border-color: var(--lagoon-deeper); color: #fff; }
.stApp [data-testid="stBaseButton-secondary"], .stApp [data-testid="stBaseButton-secondaryFormSubmit"], .stApp [data-testid="stBaseButton-secondaryDownload"], .stApp [data-testid="stBaseButton-primaryDownload"] { background: var(--surface); border: 1.5px solid var(--rule-strong); color: var(--ink); }
.stApp [data-testid="stBaseButton-secondary"]:hover, .stApp [data-testid="stBaseButton-secondaryFormSubmit"]:hover { background: var(--lagoon-wash); border-color: var(--lagoon-deep); color: var(--lagoon-deeper); }
.stApp [data-testid="stBaseButton-tertiary"] { background: transparent; border: 0; color: var(--lagoon-deep); text-decoration: underline; text-underline-offset: 3px; padding-left: 0; padding-right: 0; font-weight: 400; }
.stApp [data-testid="stBaseButton-tertiary"]:hover { color: var(--lagoon-deeper); background: transparent; }
.stApp [data-testid^="stBaseButton-"]:disabled { opacity: .55; cursor: not-allowed; }
[class*="st-key-danger"] [data-testid^="stBaseButton-"] { color: var(--brick); border-color: var(--brick); }
[class*="st-key-danger"] [data-testid^="stBaseButton-"]:hover { background: var(--brick-wash); border-color: var(--brick); color: var(--brick); }

/* ───────── Form controls ───────── */
[data-testid="stWidgetLabel"] p, .stApp label p { font-size: .92rem; font-weight: 700; color: var(--ink); }
.stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextAreaRootElement"], .stApp [data-testid="stNumberInputContainer"],
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div, .stApp [data-testid="stSelectbox"] > div > div {
    background: var(--surface) !important; border-radius: var(--r-control) !important; border: 1px solid var(--rule-strong) !important; color: var(--ink); box-shadow: none;
}
.stApp [data-testid="stTextInputRootElement"]:focus-within, .stApp [data-testid="stTextAreaRootElement"]:focus-within, .stApp [data-testid="stNumberInputContainer"]:focus-within,
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within, .stApp [data-testid="stSelectbox"] > div > div:focus-within { border-color: var(--lagoon-deep) !important; box-shadow: 0 0 0 1px var(--lagoon-deep) !important; }
.stApp [data-testid="stTextInputRootElement"] input, .stApp [data-testid="stTextAreaRootElement"] textarea, .stApp [data-testid="stNumberInputContainer"] input,
.stApp [data-baseweb="input"] input, .stApp [data-baseweb="textarea"] textarea { background: transparent !important; color: var(--ink); }
.stApp [data-testid="stPageLink"] a { color: var(--lagoon-deep); text-decoration: underline; text-underline-offset: 3px; font-size: .95rem; }
.stApp input::placeholder, .stApp textarea::placeholder { color: #566B7B; opacity: 1; }
[data-testid="stForm"] { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: 1.35rem 1.35rem 1.1rem; }
[data-testid="stFileUploaderDropzone"] { background: var(--surface); border: 1.5px dashed var(--rule-strong); border-radius: var(--r-card); }
[data-testid="stExpander"] details { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); }
[data-testid="stAlert"] { border-radius: var(--r-control); }
[data-testid="stTabs"] [role="tab"] { font-weight: 700; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color: var(--lagoon-deep); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: var(--lagoon-deep); }
[data-testid="stCaptionContainer"] { color: var(--muted); }

/* ───────── Score bar: the signature element. One hue per part, everywhere. ───────── */
.ah-bar { display: flex; gap: 2px; height: 14px; width: 100%; }
.ah-bar-seg { background: var(--track); border-radius: 999px; overflow: hidden; position: relative; box-shadow: inset 0 0 0 1px rgba(16,38,59,.08); }
.ah-bar-seg i { border-radius: 999px; }
.ah-bar-seg i { position: absolute; inset: 0 auto 0 0; display: block; }
.ah-bar-seg.t1 i, .sw.t1, .ah-gauge.t1 i { background: var(--lagoon); }
.ah-bar-seg.t2 i, .sw.t2, .ah-gauge.t2 i { background: var(--leaf); }
.ah-bar-seg.t3 i, .sw.t3, .ah-gauge.t3 i { background: var(--marigold); }
.ah-bar-seg.t4 i, .sw.t4, .ah-gauge.t4 i { background: var(--slate); }
.ah-bar.tall { height: 24px; gap: 3px; }
.ah-bar.animate .ah-bar-seg i { animation: ah-fill .9s cubic-bezier(.2,.7,.2,1) both; }
.ah-bar.animate .ah-bar-seg:nth-child(2) i { animation-delay: .12s; }
.ah-bar.animate .ah-bar-seg:nth-child(3) i { animation-delay: .24s; }
.ah-bar.animate .ah-bar-seg:nth-child(4) i { animation-delay: .36s; }
@keyframes ah-fill { from { width: 0; } }

.ah-key { display: flex; flex-wrap: wrap; gap: .25rem 1rem; font-size: .82rem; color: var(--muted); padding: .65rem 0 .55rem; border-top: 1px solid var(--rule); }
.ah-key span { display: inline-flex; align-items: center; gap: .35rem; }
.ah-key .sw { margin: 0; border-radius: 50%; }
.ah-pill { font-size: .78rem; font-weight: 700; padding: .15rem .6rem; border-radius: 999px; background: var(--marigold-wash); color: var(--marigold-deep); white-space: nowrap; }
.ah-legend { display: grid; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: .5rem 1.25rem; margin-top: .85rem; }
.ah-legend div { font-size: .88rem; line-height: 1.35; color: var(--muted); }
.ah-legend b { display: block; font-family: var(--display); font-size: 1.4rem; color: var(--ink); line-height: 1.15; font-variant-numeric: tabular-nums; }
.sw { display: inline-block; width: .7rem; height: .7rem; border-radius: 3px; margin-right: .4rem; vertical-align: -1px; }

/* Part-by-part gauges (recruiter's candidate sheet) */
.ah-gauges { display: grid; gap: .8rem; margin-top: 1.1rem; }
.ah-gauge-row { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: .2rem .75rem; align-items: baseline; }
.ah-gauge-row .name { font-weight: 700; font-size: .95rem; }
.ah-gauge-row .name span { font-weight: 400; color: var(--muted); margin-left: .35rem; font-size: .85rem; }
.ah-gauge-row .val { font-family: var(--display); font-weight: 700; font-size: 1.05rem; font-variant-numeric: tabular-nums; }
.ah-gauge-row .val small { font-family: var(--body); font-weight: 400; color: var(--muted); font-size: .78rem; }
.ah-gauge { grid-column: 1 / -1; height: 10px; background: var(--track); border-radius: 999px; overflow: hidden; position: relative; }
.ah-gauge i { position: absolute; inset: 0 auto 0 0; display: block; border-radius: 999px; }

.ah-score { font-family: var(--display); font-weight: 800; font-size: 1.8rem; line-height: 1; color: var(--ink); font-variant-numeric: tabular-nums; letter-spacing: -0.02em; }
.ah-score small { font-family: var(--body); font-weight: 400; font-size: .8rem; color: var(--muted); margin-left: .15rem; letter-spacing: 0; }

/* ───────── People: initials badges and company tiles ───────── */
.ah-badge, .ah-tile { flex: none; display: inline-flex; align-items: center; justify-content: center; font-family: var(--display); font-weight: 800; line-height: 1; }
.ah-badge { width: 2.5rem; height: 2.5rem; border-radius: 50%; font-size: .95rem; }
.ah-badge.lg { width: 3.5rem; height: 3.5rem; font-size: 1.3rem; }
.ah-tile { width: 2.75rem; height: 2.75rem; border-radius: 10px; font-size: 1.2rem; }
.c1 { background: var(--lagoon-wash); color: var(--lagoon-deeper); }
.c2 { background: var(--leaf-wash); color: var(--leaf-deep); }
.c3 { background: var(--marigold-wash); color: var(--marigold-deep); }
.c4 { background: var(--slate-wash); color: var(--slate-deep); }

/* ───────── Cards ───────── */
.ah-cards { display: grid; gap: .85rem; margin-bottom: 1rem; }
.ah-card { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: 1.1rem 1.25rem; }
.ah-card-head { display: flex; align-items: center; gap: .9rem; }
.ah-card-head .grow { flex: 1; min-width: 0; }
.ah-row-title { font-family: var(--display); font-weight: 700; font-size: 1.15rem; line-height: 1.25; letter-spacing: -0.01em; color: var(--ink); overflow-wrap: anywhere; }
.ah-row-sub { font-size: .9rem; color: var(--muted); margin-top: .15rem; overflow-wrap: anywhere; }
.ah-score-line { display: flex; align-items: center; gap: 1rem; margin-top: .9rem; }
.ah-score-line .ah-bar { flex: 1; }
.ah-score-line .ah-score { min-width: 4.2rem; }
.ah-card-note { margin-top: .9rem; padding-top: .8rem; border-top: 1px solid var(--rule); font-size: .88rem; color: var(--muted); line-height: 1.5; }
.ah-card-note b { color: var(--ink); }
.ah-meta { display: flex; flex-wrap: wrap; gap: .2rem 1.25rem; color: var(--muted); font-size: .92rem; margin: .15rem 0 .1rem; }

/* Applicant rows built from Streamlit columns (recruiter review list) */
[class*="st-key-cand_"] { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: .75rem .85rem; margin-bottom: .55rem; transition: border-color .15s; }
[class*="st-key-cand_"]:hover { border-color: var(--rule-strong); }
[class*="st-key-cand_sel_"] { border: 2px solid var(--lagoon-deep); padding: calc(.75rem - 1px) calc(.85rem - 1px); background: #F6FBFC; }
[class*="st-key-cand_"] [data-testid="stMarkdownContainer"] { padding-bottom: .1rem; }
.ah-cand { display: flex; align-items: center; gap: .8rem; }
.ah-cand .grow { flex: 1; min-width: 0; }
.ah-cand .ah-score-line { margin-top: .5rem; }
.ah-rank { font-family: var(--display); font-weight: 800; font-size: 1.2rem; color: var(--muted); font-variant-numeric: tabular-nums; }

/* Filter pills (status filter in the review list) */
.st-key-filters [data-testid="stRadioGroup"] { gap: .4rem; flex-wrap: wrap; }
.st-key-filters [data-testid="stRadioOption"] { padding: .35rem .9rem; margin: 0; border-radius: 999px; border: 1.5px solid var(--rule-strong); background: var(--surface); cursor: pointer; }
.st-key-filters [data-testid="stRadioOption"] > div > div:first-child { display: none; }
.st-key-filters [data-testid="stRadioOption"] p { font-size: .9rem; font-weight: 400; }
.st-key-filters [data-testid="stRadioOption"][data-selected="true"] { background: var(--ink); border-color: var(--ink); }
.st-key-filters [data-testid="stRadioOption"][data-selected="true"] p { color: #fff; font-weight: 700; }

/* ───────── Chips ───────── */
.ah-chip { display: inline-flex; align-items: center; gap: .4rem; padding: .22rem .7rem; border-radius: 999px; font-size: .82rem; font-weight: 700; line-height: 1.3; background: var(--slate-wash); color: var(--slate-deep); white-space: nowrap; }
.ah-chip i { width: .5rem; height: .5rem; border-radius: 50%; background: var(--slate); display: inline-block; }
.ah-chip-pending { background: var(--marigold-wash); color: var(--marigold-deep); } .ah-chip-pending i { background: var(--marigold); }
.ah-chip-shortlisted { background: var(--leaf-wash); color: var(--leaf-deep); } .ah-chip-shortlisted i { background: var(--leaf); }
.ah-chip-rejected { background: var(--brick-wash); color: #7B2018; } .ah-chip-rejected i { background: var(--brick); }
.ah-skills { display: flex; flex-wrap: wrap; gap: .35rem; margin-top: .5rem; margin-bottom: .6rem; }
.ah-skill { font-size: .82rem; padding: .15rem .6rem; border-radius: 6px; background: var(--lagoon-wash); color: var(--lagoon-deeper); line-height: 1.4; }
.ah-skill.miss { background: transparent; border: 1px dashed var(--rule-strong); color: var(--muted); }

/* ───────── Journey strip (candidate progress) ───────── */
.ah-journey { list-style: none; margin: 0 0 1.5rem; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .75rem; counter-reset: j; }
.ah-journey li { counter-increment: j; position: relative; background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: .85rem 1rem .85rem 3.2rem; }
.ah-journey li::before { content: counter(j); position: absolute; left: .9rem; top: .85rem; width: 1.75rem; height: 1.75rem; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-family: var(--display); font-weight: 800; background: var(--track); color: var(--slate-deep); }
.ah-journey li.done::before { content: "\\2713"; background: var(--leaf); color: #fff; }
.ah-journey li.now { border: 2px solid var(--lagoon-deep); padding: calc(.85rem - 1px) calc(1rem - 1px) calc(.85rem - 1px) calc(3.2rem - 1px); }
.ah-journey li.now::before { background: var(--lagoon-deep); color: #fff; }
.ah-journey b { display: block; font-family: var(--display); font-size: 1.05rem; }
.ah-journey span { font-size: .85rem; color: var(--muted); }

/* ───────── Empty state, panels, auth ───────── */
.ah-empty { background: var(--surface); border: 1.5px dashed var(--rule-strong); border-radius: var(--r-card); padding: 1.75rem 1.5rem; margin-bottom: 1rem; }
.ah-empty b { display: block; font-family: var(--display); font-size: 1.3rem; margin-bottom: .3rem; }
.ah-empty p { margin: 0; color: var(--muted); max-width: 36rem; line-height: 1.5; }
.ah-panel { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: 1.35rem 1.4rem; }
.ah-panel h3 { margin: 0; font-size: 1.4rem; }
.ah-panel .meta { color: var(--muted); font-size: .92rem; overflow-wrap: anywhere; }
.ah-sheet-head { display: flex; align-items: center; gap: 1rem; margin-bottom: 1.1rem; }
.ah-auth-head { margin-bottom: 1.25rem; }
.ah-auth-head h1 { font-size: 2.2rem; line-height: 1.1; margin: 0 0 .45rem; padding: 0; font-weight: 800; font-variation-settings: "wdth" 88; letter-spacing: -0.03em; }
.ah-auth-head p { color: var(--muted); margin: 0; line-height: 1.5; }
.st-key-auth_aside { background: var(--lagoon); color: #fff; border-radius: var(--r-panel); padding: 2rem 1.75rem; min-height: 22rem; display: flex; flex-direction: column; justify-content: space-between; }
.st-key-auth_aside * { color: #fff; }
.ah-aside h2 { font-size: clamp(1.7rem, 2.6vw, 2.3rem); line-height: 1.05; font-weight: 800; font-variation-settings: "wdth" 85; margin: 0 0 .75rem; color: #fff; }
.ah-aside p { line-height: 1.55; margin: 0; max-width: 22rem; }
.ah-aside .mini { background: #fff; border-radius: var(--r-card); padding: 1rem 1.1rem; margin-top: 2rem; color: var(--ink); }
.ah-aside .mini b, .ah-aside .mini span { color: var(--ink); }
.ah-aside .mini span { font-size: .85rem; display: block; margin-bottom: .55rem; }
.ah-avatar { width: 96px; height: 96px; border-radius: 50%; background: var(--lagoon-wash); color: var(--lagoon-deeper); display: flex; align-items: center; justify-content: center; font-family: var(--display); font-weight: 800; font-size: 2.4rem; overflow: hidden; margin-bottom: .75rem; }
.ah-avatar img { width: 100%; height: 100%; object-fit: cover; }

/* ───────── Home page ───────── */
.st-key-hero { background: var(--lagoon); border-radius: var(--r-panel); padding: clamp(1.4rem, 3.5vw, 3rem); }
.ah-hero h1 { font-size: clamp(2.6rem, 6vw, 4.9rem); line-height: .98; letter-spacing: -0.035em; margin: 0 0 1.1rem; padding: 0; font-weight: 800; font-variation-settings: "wdth" 80; color: #fff; }
.ah-hero p { font-size: 1.15rem; line-height: 1.6; color: #fff; max-width: 31rem; margin: 0 0 1.6rem; }
.st-key-hero [data-testid="stBaseButton-primary"] { background: var(--marigold); border-color: var(--marigold); color: var(--ink); }
.st-key-hero [data-testid="stBaseButton-primary"]:hover { background: #FFC24D; border-color: #FFC24D; color: var(--ink); }
.st-key-hero [data-testid="stBaseButton-secondary"] { background: transparent; border: 1.5px solid #fff; color: #fff; }
.st-key-hero [data-testid="stBaseButton-secondary"]:hover { background: rgba(255,255,255,.16); color: #fff; border-color: #fff; }
.st-key-hero button:focus-visible { outline-color: #fff !important; }
.ah-specimen { background: var(--surface); border-radius: var(--r-card); padding: 1.15rem 1.25rem .5rem; color: var(--ink); }
.ah-specimen-head { display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; align-items: baseline; padding-bottom: .8rem; border-bottom: 1px solid var(--rule); }
.ah-specimen-head b { font-family: var(--display); font-size: 1.2rem; }
.ah-specimen-head span { font-size: .82rem; color: var(--muted); }
.ah-spec-row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "badge who score" ". bar bar"; gap: .15rem .8rem; align-items: center; padding: .85rem 0; border-top: 1px solid var(--rule); }
.ah-spec-row:first-of-type { border-top: 0; }
.ah-spec-row .ah-badge { grid-area: badge; }
.ah-spec-row .who { grid-area: who; font-weight: 700; line-height: 1.25; }
.ah-spec-row .who small { display: block; font-weight: 400; color: var(--muted); font-size: .84rem; }
.ah-spec-row .ah-score { grid-area: score; font-size: 1.5rem; }
.ah-spec-row .ah-bar { grid-area: bar; margin-top: .35rem; }
.ah-spec-foot { font-size: .8rem; color: var(--muted); padding: .65rem 0 .5rem; border-top: 1px solid var(--rule); }

.ah-factors { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: 1rem; margin: 1.15rem 0 .5rem; }
.ah-factor { background: var(--surface); border-radius: var(--r-card); border-top: 6px solid var(--lagoon); padding: 1rem 1.1rem 1.15rem; }
.ah-factor.t2 { border-top-color: var(--leaf); } .ah-factor.t3 { border-top-color: var(--marigold); } .ah-factor.t4 { border-top-color: var(--slate); }
.ah-factor .w { font-family: var(--display); font-weight: 800; font-size: 2.6rem; line-height: 1; letter-spacing: -0.03em; color: var(--ink); }
.ah-factor .w small { font-size: 1.1rem; font-weight: 700; color: var(--muted); }
.ah-factor h3 { font-size: 1.1rem; margin: .4rem 0 .3rem; }
.ah-factor p { margin: 0; font-size: .95rem; line-height: 1.55; color: var(--muted); }

.ah-split { display: grid; grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr)); gap: 1rem; margin-top: 1rem; }
.ah-split .ah-card h3 { font-size: 1.35rem; margin: 0 0 .6rem; }
.ah-split ul { margin: 0; padding-left: 1.1rem; }
.ah-split li { margin: .45rem 0; line-height: 1.5; }

.stApp ol.ah-steps { counter-reset: step; list-style: none; margin: 1rem 0 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); gap: 1.25rem 2rem; }
.ah-steps li { counter-increment: step; padding-left: 2.8rem; position: relative; }
.ah-steps li::before { content: counter(step); position: absolute; left: 0; top: -.1rem; width: 2rem; height: 2rem; border-radius: 50%; background: var(--ink); color: #fff; font-family: var(--display); font-weight: 800; display: flex; align-items: center; justify-content: center; }
.ah-steps b { display: block; font-family: var(--display); font-size: 1.05rem; margin-bottom: .15rem; }
.ah-steps span { color: var(--muted); font-size: .95rem; line-height: 1.5; }

/* ───────── Bordered containers (job cards) ───────── */
[class*="st-key-jobcard_"] { background: var(--surface); border: 1px solid var(--rule); border-radius: var(--r-card); padding: 1.15rem 1.25rem 1rem; margin-bottom: .85rem; }
[class*="st-key-jobcard_"] [data-testid="stExpander"] details { border: 0; border-top: 1px solid var(--rule); border-radius: 0; background: transparent; margin-top: .5rem; }
.ah-desc { white-space: pre-line; line-height: 1.6; max-width: 46rem; color: var(--ink); }

/* ───────── Legal pages and footer ───────── */
.st-key-site_footer { margin-top: 3rem; border-top: 1px solid var(--rule-strong); padding-top: .5rem; }
.stApp .legal-doc { max-width: 46rem; line-height: 1.7; }
.stApp .legal-footer { color: var(--muted); font-size: .85rem; padding: .5rem 0 2rem; }

/* ───────── Responsive ───────── */
@media (max-width: 720px) {
    [data-testid="stMainBlockContainer"], .block-container { padding: .9rem 1rem 2.5rem; }
    .ah-head h1, .ah-auth-head h1 { font-size: 2rem; }
    .ah-who { text-align: left; }
    .st-key-auth_aside { display: none; }
    .ah-journey { grid-template-columns: 1fr; }
    .ah-score-line .ah-score { min-width: 3.4rem; }
}

/* ───────── Accessibility: visible keyboard focus and calm motion ───────── */
.stApp button:focus-visible, .stApp a:focus-visible, .stApp input:focus-visible, .stApp textarea:focus-visible,
.stApp [role="tab"]:focus-visible, .stApp [data-baseweb="select"]:focus-within,
.stApp [data-baseweb="radio"]:focus-within, .stApp [data-baseweb="checkbox"]:focus-within, .stApp label:focus-within {
    outline: 3px solid var(--lagoon-deeper) !important; outline-offset: 2px !important;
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
        '<svg width="28" height="22" viewBox="0 0 28 22" aria-hidden="true" focusable="false">'
        '<rect y="0" width="28" height="6" rx="2" fill="#0F7C96"/>'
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


def score_bar(scores: dict, *, tall: bool = False, animate: bool = False) -> str:
    """Four segments (widths = weights), each filled by how much of that part was earned."""
    parts, label = [], []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        v = _num(scores.get(key))
        parts.append(f'<span class="ah-bar-seg t{i}" style="flex:{weight} 1 0"><i style="width:{0 if v is None else v:.0f}%"></i></span>')
        label.append(f"{name} {show(v)}")
    overall = show(scores.get("overall_score"))
    if all(_num(scores.get(k)) is None for k, _n, _w in FACTORS):
        label = ["Not scored yet"]
        overall = None
    cls = "ah-bar" + (" tall" if tall else "") + (" animate" if animate else "")
    return f'<div class="{cls}" role="img" aria-label="{("Overall score " + overall + " out of 100. " + esc(", ".join(label))) if overall else "Not scored yet"}">{"".join(parts)}</div>'


def score_key() -> str:
    """A compact colour key: which hue is which part."""
    items = "".join(f'<span><i class="sw t{i}"></i>{esc(name)} {weight}%</span>' for i, (_k, name, weight) in enumerate(FACTORS, start=1))
    return f'<div class="ah-key" aria-label="Colour key">{items}</div>'


def score_legend(scores: dict) -> str:
    """Numbers behind the bar: each part, its score, and how much it counts toward the total."""
    cells = []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        cells.append(f'<div><b>{show(scores.get(key))}</b><span class="sw t{i}"></span>{esc(name)} ({weight}%)</div>')
    return f'<div class="ah-legend">{"".join(cells)}</div>'


def gauges(scores: dict) -> str:
    """One labelled gauge per part, with the points it adds to the overall score."""
    rows = []
    for i, (key, name, weight) in enumerate(FACTORS, start=1):
        v = _num(scores.get(key))
        earned = 0 if v is None else v * weight / 100
        rows.append(
            '<div class="ah-gauge-row">'
            f'<span class="name">{esc(name)}<span>counts {weight}%</span></span>'
            f'<span class="val">{show(v)}<small> / 100</small></span>'
            f'<div class="ah-gauge t{i}" role="img" aria-label="{esc(name)}: {show(v)} out of 100, adds {earned:.1f} of {weight} points">'
            f'<i style="width:{0 if v is None else v:.0f}%"></i></div></div>'
        )
    return f'<div class="ah-gauges">{"".join(rows)}</div>'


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


def auth_aside(headline: str, body: str) -> None:
    """The lagoon panel beside the sign-in and sign-up forms (hidden on phones so the form comes first)."""
    example = {"overall_score": 82, "semantic_score": 80, "skills_score": 100, "experience_score": 75, "verification_score": 70}
    with st.container(key="auth_aside"):
        st.markdown(
            f'<div class="ah-aside"><h2>{esc(headline)}</h2><p>{esc(body)}</p>'
            f'<div class="mini"><span>Example score, made-up applicant</span>{score_bar(example, animate=True)}</div></div>',
            unsafe_allow_html=True,
        )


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
    """One application as a card: company tile, job, status, score bar. ``detail`` adds the skills feedback."""
    from safe import esc_stored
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
            parts.append(f"<div><b>Skills found in your resume</b>{skill_chips(found)}</div>")
        if missing:
            parts.append(
                '<div><b>Skills the job asks for that we did not find</b>'
                f'{skill_chips(missing, missing=True)}'
                "<div>If you have these skills, add them to your resume and apply again with the new file.</div></div>"
            )
        if parts:
            note = f'<div class="ah-card-note">{"".join(parts)}</div>'
    return (
        '<div class="ah-card">'
        f'<div class="ah-card-head">{tile(company_name or title)}'
        f'<div class="grow"><div class="ah-row-title">{title}</div><div class="ah-row-sub">{sub}</div></div>'
        f'{status_chip(app.get("status"))}</div>'
        f'<div class="ah-score-line"><span class="ah-score">{show(app.get("overall_score"))}<small>/100</small></span>{score_bar(app)}</div>'
        f'{note}</div>'
    )


def ledger(rows: list[str]) -> str:
    return '<div class="ah-cards">' + "".join(rows) + "</div>"
