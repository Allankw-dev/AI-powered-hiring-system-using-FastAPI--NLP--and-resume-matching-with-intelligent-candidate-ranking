import streamlit as st

import router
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


APPLIED_ORDER = ["David Kiptoo", "Amina Hassan", "Wanjiru Mwangi", "Brian Otieno"]  # the order before ranking


def _specimen() -> str:
    """The ranked list. It opens in the order people applied and slides into rank (see "Motion" in app.css)."""
    rows = []
    for place, (name, detail, scores) in enumerate(sorted(EXAMPLE_APPLICANTS, key=lambda a: -a[2]["overall_score"])):
        rows.append(
            f'<div class="ah-spec-row" style="--from:{APPLIED_ORDER.index(name) - place}">'
            f'<span class="ah-rank">{place + 1}</span>{theme.badge(name)}'
            f'<span class="who">{name}<small>{detail}</small></span>'
            f'<span class="ah-score">{theme.counting(scores["overall_score"])}</span>'
            f'{theme.score_bar(scores)}'
            '</div>'
        )
    return (
        '<div class="ah-specimen play">'
        f'<div class="ah-specimen-head"><b>{EXAMPLE_JOB}</b><span class="ah-pill">Made-up applicants</span></div>'
        + "".join(rows)
        + theme.score_key()
        + '</div>'
    )


def _parts() -> str:
    """The four parts, each with a bar as long as its share of the score."""
    text = {
        "semantic_score": ("Text match", "How closely the wording of the resume overlaps with the wording of the job post."),
        "skills_score": ("Skills", 'Which of the skills the job asks for appear in the resume. The software recognises <b class="stat-number">126</b> common skills and also looks for any extra ones the recruiter lists.'),
        "experience_score": ("Experience", "Years of experience found in the resume, compared with the minimum the job asks for."),
        "verification_score": ("Consistency", "Basic checks such as missing contact details or dates in the future. A flag is a prompt for a person to take a look, not proof of anything."),
    }
    rows = []
    for i, (key, _label, weight) in enumerate(FACTORS, start=1):
        title, body = text[key]
        rows.append(
            f'<li class="t{i}" style="--w:{weight}"><div class="len" aria-hidden="true">{weight}%</div>'
            f'<div><h3>{title}<span class="ah-sr">, {weight}% of the score</span></h3><p>{body}</p></div></li>'
        )
    return '<ul class="ah-parts">' + "".join(rows) + "</ul>"


def _start_buttons(where: str):
    with st.container(horizontal=True):
        if st.button("Create free account", key=f"home_signup_{where}", type="primary"):
            router.go("Sign Up")
        if st.button("Log in", key=f"home_login_{where}"):
            router.go("Login")


def render():
    with st.container(key="hero"):
        left, right = st.columns([1.05, 1], gap="large", vertical_alignment="center")
        with left:
            theme.html(
                '<div class="ah-hero"><h1>See why each applicant ranks where they do.</h1>'
                "<p>Candidates upload a resume and apply. Recruiters get a ranked list, with every score broken into four parts. "
                "The software sorts the list; a person makes every hiring decision.</p></div>"
            )
            _start_buttons("top")
        with right:
            theme.html(_specimen())

    theme.section_title(
        "How a score is built",
        "Every application gets a score from 0 to 100, made of four parts. Each part keeps its own colour wherever you see a score.",
    )
    theme.html(_parts())

    theme.section_title("Built for both sides of the table")
    theme.html(
        '<div class="ah-split"><div><h3>If you are applying</h3><ul>'
        "<li>See how well each open job fits your resume before you apply.</li>"
        "<li>See your score for each job, the skills we found, and the skills the job asked for that we did not.</li>"
        "<li>Follow every application from sent to decided, and withdraw if you change your mind.</li>"
        "<li>Download or delete everything we hold about you, whenever you want.</li></ul></div>"
        "<div><h3>If you are hiring</h3><ul>"
        "<li>Post a job with the skills and years of experience it needs.</li>"
        "<li>Compare applicants side by side, with names hidden if you prefer.</li>"
        "<li>Drag applicants from waiting to shortlisted, and undo a decision.</li>"
        "<li>Email candidates from a template and keep private notes.</li></ul></div></div>"
    )

    theme.section_title("Ready to try it?", "Creating an account is free. Candidates must be 18 or older.")
    _start_buttons("end")
