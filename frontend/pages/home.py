import streamlit as st

import theme
from theme import FACTORS


def _example(name, detail, semantic, skills, experience, verification):
    """One made-up applicant; the overall score is worked out with the same weights the backend uses."""
    scores = {
        "semantic_score": semantic, "skills_score": skills,
        "experience_score": experience, "verification_score": verification,
    }
    scores["overall_score"] = sum(scores[key] * weight / 100 for key, _label, weight in FACTORS)
    return name, detail, scores


EXAMPLE_JOB = "Customer support lead"
EXAMPLE_APPLICANTS = [
    _example("Wanjiru Mwangi", "6 years in support teams", 78, 100, 100, 90),
    _example("Brian Otieno", "4 years in sales and support", 64, 75, 100, 90),
    _example("Amina Hassan", "2 years, mostly back office", 55, 50, 60, 100),
    _example("David Kiptoo", "1 year, different field", 40, 25, 33, 70),
]


def _specimen() -> str:
    rows = []
    for name, detail, scores in sorted(EXAMPLE_APPLICANTS, key=lambda a: -a[2]["overall_score"]):
        rows.append(
            '<div class="ah-spec-row">'
            f'{theme.badge(name)}'
            f'<span class="who">{name}<small>{detail}</small></span>'
            f'<span class="ah-score">{theme.show(scores["overall_score"])}</span>'
            f'{theme.score_bar(scores, animate=True)}'
            '</div>'
        )
    return (
        '<div class="ah-specimen">'
        f'<div class="ah-specimen-head"><b>{EXAMPLE_JOB}</b><span class="ah-pill">Made-up data</span></div>'
        + "".join(rows)
        + theme.score_key()
        + '<div class="ah-spec-foot">Best match first. A longer filled part means that part scored higher.</div>'
        '</div>'
    )


def _master_bar() -> str:
    """The four parts at full length, to show how much each counts toward the total of 100."""
    segs = "".join(
        f'<span class="ah-bar-seg t{i}" style="flex:{weight} 1 0"><i style="width:100%"></i></span>'
        for i, (_k, _n, weight) in enumerate(FACTORS, start=1)
    )
    label = ", ".join(f"{name} {weight}" for _k, name, weight in FACTORS)
    return f'<div class="ah-bar tall" role="img" aria-label="A full score of 100 is made of: {label}">{segs}</div>'


def _factor_cards() -> str:
    text = {
        "semantic_score": ("Text match", "How closely the wording of the resume overlaps with the wording of the job post."),
        "skills_score": ("Skills", 'Which of the skills the job asks for appear in the resume. The software recognises <b class="stat-number">126</b> common skills and also looks for any extra ones the recruiter lists.'),
        "experience_score": ("Experience", "Years of experience found in the resume, compared with the minimum the job asks for."),
        "verification_score": ("Consistency", "Basic checks such as missing contact details or dates in the future. A flag is a prompt for a person to take a look, not proof of anything."),
    }
    cards = []
    for i, (key, _label, weight) in enumerate(FACTORS, start=1):
        title, body = text[key]
        cards.append(
            f'<div class="ah-factor t{i}"><div class="w" aria-hidden="true">{weight}<small>%</small></div>'
            f'<h3>{title}, {weight}% of the score</h3><p>{body}</p></div>'
        )
    return '<div class="ah-factors">' + "".join(cards) + "</div>"


def _go(page: str):
    st.session_state.page = page
    st.rerun()


def render():
    with st.container(key="hero"):
        st.markdown(theme.decor(), unsafe_allow_html=True)
        left, right = st.columns([1.05, 1], gap="large", vertical_alignment="center")

        with left:
            st.markdown(
                '<div class="ah-hero"><h1>See why each applicant ranks where they do.</h1>'
                "<p>Candidates upload a resume and apply. Recruiters get a ranked list, with every score broken into four parts. "
                "The software sorts the list; a person makes every hiring decision.</p></div>",
                unsafe_allow_html=True,
            )
            b1, b2, _ = st.columns([1.5, 1, .6])
            with b1:
                if st.button("Create free account", key="home_signup", type="primary", use_container_width=True):
                    _go("Sign Up")
            with b2:
                if st.button("Log in", key="home_login", use_container_width=True):
                    _go("Login")

        with right:
            st.markdown(_specimen(), unsafe_allow_html=True)

    theme.section_title("How a score is built")
    st.markdown(
        '<p class="ah-note">Every application gets a score from 0 to 100. It is made of four parts that count for different amounts, '
        "and each part keeps its own colour wherever you see a score.</p>"
        + _master_bar()
        + _factor_cards(),
        unsafe_allow_html=True,
    )

    theme.section_title("Built for both sides of the table")
    st.markdown(
        '<div class="ah-split">'
        '<div class="ah-card">' + theme.art("candidate") + '<h3>If you are applying</h3><ul>'
        "<li>Upload one resume, then apply to as many jobs as you like.</li>"
        "<li>See your score for each job, the skills we found, and the skills the job asked for that we did not.</li>"
        "<li>Delete your account and all your data whenever you want.</li></ul></div>"
        '<div class="ah-card">' + theme.art("recruiter") + '<h3>If you are hiring</h3><ul>'
        "<li>Post a job with the skills and years of experience it needs.</li>"
        "<li>Open any applicant to see how each of the four parts added up.</li>"
        "<li>Shortlist or reject, and send an email from a template.</li></ul></div>"
        "</div>",
        unsafe_allow_html=True,
    )

    theme.section_title("From job post to decision")
    st.markdown(
        '<ol class="ah-steps">'
        "<li><b>A recruiter posts a job</b><span>with the skills and years of experience it needs.</span></li>"
        "<li><b>Candidates apply</b><span>by uploading a PDF or text resume.</span></li>"
        "<li><b>The software scores each application</b><span>and shows how the score was made up.</span></li>"
        "<li><b>A person decides</b><span>Recruiters review the ranked list, then shortlist or reject.</span></li>"
        "</ol>",
        unsafe_allow_html=True,
    )

    theme.section_title("Ready to try it?")
    st.markdown('<p class="ah-note">Creating an account is free. Candidates must be 18 or older.</p>', unsafe_allow_html=True)
    c1, c2, _ = st.columns([1.3, 1, 2])
    with c1:
        if st.button("Create free account", key="home_signup_2", type="primary", use_container_width=True):
            _go("Sign Up")
    with c2:
        if st.button("Log in", key="home_login_2", use_container_width=True):
            _go("Login")
