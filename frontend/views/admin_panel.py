import streamlit as st

import board
import insights
import theme
from safe import esc, esc_stored, plain
from api import (
    top_candidates,
    shortlist_candidate,
    reject_candidate,
    send_candidate_email,
    create_job,
    list_jobs,
    update_job,
    delete_job,
    rescore_job,
    reopen_application,
    list_notes,
    add_note,
    delete_note,
    error_message,
)

TEMPLATES = {
    "Shortlisted": (
        "Update on your application for {job}",
        "Dear {name},\n\nThank you for applying for {job} at {company}. After reviewing applications, "
        "we are pleased to tell you that you have been shortlisted for the next stage.\n\n"
        "We will contact you soon with the details.\n\nBest regards,\nThe hiring team",
    ),
    "Not selected": (
        "Update on your application for {job}",
        "Dear {name},\n\nThank you for applying for {job} at {company} and for the time you put into your application. "
        "After reviewing applications, we have decided not to take it forward for this role.\n\n"
        "We wish you every success in your search.\n\nBest regards,\nThe hiring team",
    ),
    "Write my own": ("", ""),
}


def _go_toast(message: str):
    st.session_state["toast"] = message
    st.rerun()


# ───────────────────────── applicants ─────────────────────────
PAGE_SIZE = 10
MAX_APPLICANTS = 100  # the most the backend sends at once


def _who(c: dict, blind: bool) -> str:
    """The name to show: in blind review mode it is only 'Applicant 12', so scores and skills speak first."""
    return insights.blind_name(c["application_id"]) if blind else str(c.get("applicant_name", ""))


DECISIONS = {
    "shortlisted": (shortlist_candidate, "Applicant shortlisted."),
    "rejected": (reject_candidate, "Marked as not selected."),
    "waiting": (reopen_application, "Back to waiting."),
}


def _decide(app_id: int, to: str):
    """Carry out a decision and draw the page again, with the result as a message."""
    action, done = DECISIONS[to]
    response = action(app_id)
    if response.status_code == 200:
        _go_toast(done)
    st.session_state["notice"] = error_message(response, "Could not change this application.")
    st.rerun()


@st.dialog("Mark as not selected?", on_dismiss="rerun")
def _confirm_reject(app_id: int, name: str):
    st.write(f"{theme.label(name)} will see that they were not selected. You can undo this later.")
    with st.container(horizontal=True):
        with st.container(key="danger_reject", width="content"):
            sure = st.button("Not selected", key="reject_yes")
        if st.button("Cancel", key="reject_no"):
            st.rerun()
    if sure:
        _decide(app_id, "rejected")


def _decide_buttons(c: dict, blind: bool):
    app_id, group = c["application_id"], insights.status_group(c.get("status"))
    if group == "withdrawn":
        st.info("The candidate withdrew this application, so there is nothing to decide.")
        return
    with st.container(horizontal=True):
        if group != "shortlisted" and st.button("Shortlist", key=f"shortlist_{app_id}", type="primary"):
            _decide(app_id, "shortlisted")
        if group != "rejected":
            with st.container(key="danger_zone", width="content"):
                if st.button("Not selected", key=f"reject_{app_id}"):
                    _confirm_reject(app_id, _who(c, blind))
        if group != "waiting" and st.button("Undo decision", key=f"reopen_{app_id}"):
            _decide(app_id, "waiting")


def _notes_panel(c: dict):
    app_id = c["application_id"]
    count = c.get("notes_count") or 0
    with st.expander(f"Notes and tags ({count})"):
        response = list_notes(app_id)
        notes = response.json() if response.status_code == 200 else []
        for n in notes:
            theme.html(
                f'<div class="ah-note-item">{esc(n["note"])}{theme.skill_chips(n.get("tags"))}'
                f'<div class="ah-row-sub">{esc(theme.fmt_date(n.get("created_at")))}</div></div>'
            )
            if n.get("mine") and st.button("Delete this note", key=f"note_del_{n['id']}", type="tertiary"):
                if delete_note(n["id"]).status_code == 200:
                    _go_toast("Note deleted.")
        with st.form(f"note_form_{app_id}", clear_on_submit=True):
            text = st.text_area("Add a private note", max_chars=1000, height=90)
            tags = st.text_input("Tags (optional, separated by commas, up to 5)", placeholder="call back, strong on APIs")
            if st.form_submit_button("Add note"):
                if not text.strip():
                    st.warning("Write a note first.")
                else:
                    r = add_note(app_id, text, tags)
                    if r.status_code == 201:
                        _go_toast("Note added.")
                    else:
                        st.error(error_message(r, "Could not add the note."))
        st.caption("Notes are only for recruiters. If the candidate asks for a copy of their data they are included, and they are erased with the candidate's account.")


def _email_panel(c: dict, blind: bool):
    app_id = c["application_id"]
    with st.expander("Email this applicant"):
        if blind:
            st.info("Turn off blind review to email this applicant, because the message uses their name.")
            return
        template = st.selectbox("Template", list(TEMPLATES), key=f"tpl_{app_id}")
        subject_t, body_t = TEMPLATES[template]
        fill = dict(
            name=plain(c.get("applicant_name", "Candidate")),
            job=plain(c.get("job_title", "the role")),
            company=plain(c.get("company", "our company")),
        )
        # The widget keys include the template, so changing the template refreshes the text.
        subject = st.text_input("Subject", value=subject_t.format(**fill), key=f"subj_{app_id}_{template}")
        body = st.text_area("Message", value=body_t.format(**fill), height=260, key=f"body_{app_id}_{template}")
        if st.button("Send email", key=f"send_{app_id}", type="primary"):
            if not subject.strip() or not body.strip():
                st.warning("Write a subject and a message first.")
            else:
                r = send_candidate_email(app_id, subject, body)
                if r.status_code == 200:
                    st.success("Email sent.")
                else:
                    st.error(error_message(r, "Could not send the email."))


def _detail_panel(c: dict, blind: bool):
    name = _who(c, blind)
    contact = "" if blind else f'<div class="meta">{esc(c.get("applicant_email", ""))}</div>'
    theme.html(
        '<div class="ah-panel">'
        f'<div class="ah-sheet-head">{theme.badge(name, large=True)}'
        f'<div><h3>{esc(name)}</h3>{contact}'
        f'<div class="meta">{esc_stored(c.get("job_title", ""))}, {esc_stored(c.get("company", ""))}</div></div></div>'
        f'<div style="display:flex;align-items:center;gap:.8rem;margin-bottom:.7rem"><span class="ah-score" style="font-size:2.6rem">{theme.show(c.get("overall_score"))}'
        f'<small>/100 overall</small></span>{theme.status_chip(c.get("status"), "admin")}</div>'
        f'{theme.score_bar(c, tall=True)}{theme.gauges(c)}'
        f'<div class="ah-summary">{esc(insights.summary_sentence(c))}</div>'
        + (f'<div style="margin-top:1.2rem"><b>Skills found</b>{theme.skill_chips(c.get("matched_skills"), have=True)}</div>' if c.get("matched_skills") else "")
        + (f'<div style="margin-top:.6rem"><b>Skills the job asks for that were not found</b>{theme.skill_chips(c.get("missing_skills"), missing=True)}</div>' if c.get("missing_skills") else "")
        + (f'<div style="margin-top:.6rem"><b>Your tags</b>{theme.skill_chips(c.get("tags"))}</div>' if c.get("tags") else "")
        + "</div>"
    )
    theme.html('<p class="ah-note" style="margin:.7rem 0 .8rem">The score helps you sort. Read the resume before you decide.</p>')
    _decide_buttons(c, blind)
    _notes_panel(c)
    _email_panel(c, blind)


def _compare_view(people: list[dict], blind: bool):
    theme.section_title("Side by side")
    cols = st.columns(len(people), gap="medium")
    for col, c in zip(cols, people):
        with col:
            name = _who(c, blind)
            theme.html(
                '<div class="ah-panel">'
                f'<div class="ah-sheet-head">{theme.badge(name)}<div><h3 style="font-size:1.15rem">{esc(name)}</h3>'
                f'<div class="meta">{esc_stored(c.get("job_title", ""))}</div></div></div>'
                f'<span class="ah-score" style="font-size:2.2rem">{theme.show(c.get("overall_score"))}<small>/100</small></span>'
                f'{theme.gauges(c)}<div class="ah-summary">{esc(insights.summary_sentence(c))}</div></div>'
            )


def _review_view(candidates: list[dict], blind: bool, job_id):
    counts = insights.funnel(candidates)
    groups = {"All": None, "Waiting": "waiting", "Shortlisted": "shortlisted", "Not selected": "rejected", "Withdrawn": "withdrawn"}
    c1, c2 = st.columns([1.9, 1], vertical_alignment="bottom")
    group = c1.segmented_control(
        "Show", list(groups), default="All", required=True, key="admin_status_filter",
        format_func=lambda g: f"{g} ({counts[groups[g] or 'total']})",
    )
    query = c2.text_input("Search applicants", placeholder="Skill, tag, job" + ("" if blind else " or name"), key="admin_search", icon=":material/search:")

    shown = [c for c in candidates
             if (groups[group] is None or insights.status_group(c.get("status")) == groups[group]) and insights.matches_query(c, query, blind)]
    if not shown:
        theme.empty_state("Nobody matches", "Change the group or the search above to see more applicants.")
        return

    # actions on what is shown: compare, export, re-score
    tools = st.columns([2.4, 1.2, 1.2], vertical_alignment="bottom")
    with tools[0]:
        labels = {f"{_who(c, blind)} ({theme.show(c.get('overall_score'))})": c for c in shown}
        picked = st.multiselect("Compare up to three applicants", list(labels), max_selections=3, key="admin_compare")
    with tools[1]:
        st.download_button("Export list (CSV)", data=insights.candidates_csv(shown, blind), file_name="applicants.csv", mime="text/csv", width="stretch")
    with tools[2]:
        if job_id is not None and st.button("Re-score this job", key="rescore_job", width="stretch",
                                            help="Run the matching again for every application, for example after you edited the job's skills."):
            r = rescore_job(job_id)
            if r.status_code == 200:
                _go_toast(r.json().get("message", "Re-scored."))
            else:
                st.error(error_message(r, "Could not re-score."))
    if len(picked) >= 2:
        _compare_view([labels[p] for p in picked], blind)

    # paging
    signature = (job_id, group, query, blind)
    if st.session_state.get("admin_sig") != signature:
        st.session_state["admin_sig"] = signature
        st.session_state["admin_page"] = 1
    page_items, pages, page = insights.paginate(shown, st.session_state.get("admin_page", 1), PAGE_SIZE)
    st.session_state["admin_page"] = page

    ids = [c["application_id"] for c in shown]
    if st.session_state.get("review_id") not in ids:
        st.session_state["review_id"] = ids[0]
    selected = next(c for c in shown if c["application_id"] == st.session_state["review_id"])

    list_col, detail_col = st.columns([1.5, 1], gap="large")

    with list_col:
        st.caption(f"{theme.plural(len(shown), 'applicant')}, best match first.")
        for index, c in enumerate(page_items, start=(page - 1) * PAGE_SIZE + 1):
            app_id = c["application_id"]
            is_sel = app_id == selected["application_id"]
            name = _who(c, blind)
            with st.container(key=f"cand_{'sel_' if is_sel else ''}{app_id}"):
                info_col, act_col = st.columns([3.6, 1.1], vertical_alignment="center")
                with info_col:
                    # Rank is per job, so it is only shown when one job is selected.
                    rank = f'<span class="ah-rank">{c.get("ranking_position") or "–"}</span>' if job_id is not None else ""
                    job_part = f'<div class="ah-row-sub">{esc_stored(c.get("job_title", ""))}</div>' if job_id is None else ""
                    theme.html(
                        f'<div class="ah-cand">{rank}{theme.badge(name)}'
                        f'<div class="grow"><div class="ah-row-title" style="font-size:1.05rem">{esc(name)}</div>{job_part}'
                        f'<div class="ah-score-line"><span class="ah-score" style="font-size:1.2rem;min-width:2rem;text-align:left">{theme.show(c.get("overall_score"))}</span>'
                        f'{theme.score_bar(c)}</div>{theme.skill_chips(c.get("tags"))}</div></div>'
                    )
                with act_col:
                    if insights.status_group(c.get("status")) != "waiting":  # only decisions and withdrawals get a chip
                        theme.html(theme.status_chip(c.get("status"), "admin"))
                    if st.button("Reviewing" if is_sel else "Review", key=f"review_{app_id}", disabled=is_sel, width="stretch"):
                        st.session_state["review_id"] = app_id
                        st.rerun()

        if pages > 1:
            prev_col, label_col, next_col = st.columns([1, 2, 1], vertical_alignment="center")
            with prev_col:
                if st.button("Previous", key="page_prev", disabled=page <= 1, width="stretch"):
                    st.session_state["admin_page"] = page - 1
                    st.rerun()
            with label_col:
                theme.html(f'<p class="ah-note" style="text-align:center;margin:0">Page {page} of {pages}</p>')
            with next_col:
                if st.button("Next", key="page_next", disabled=page >= pages, width="stretch"):
                    st.session_state["admin_page"] = page + 1
                    st.rerun()

    with detail_col:
        _detail_panel(selected, blind)


def _board_view(candidates: list[dict], blind: bool):
    st.caption("Drag a card to another column, or use its Move to menu. Everything can be undone.")
    move = board.render(candidates, blind)
    if not move:
        return
    app_id, to = move
    if to == "rejected":
        _confirm_reject(app_id, _who(next(c for c in candidates if c["application_id"] == app_id), blind))
    else:
        _decide(app_id, to)


def _insights_view(candidates: list[dict]):
    counts, spread = insights.funnel(candidates), insights.score_spread(candidates)
    averages, missing = insights.part_averages(candidates), insights.missing_skills(candidates)
    stages = [("Waiting", counts["waiting"]), ("Shortlisted", counts["shortlisted"]), ("Not selected", counts["rejected"]), ("Withdrawn", counts["withdrawn"])]

    def count_chart(rows):
        return theme.bar_rows((name, n, str(n), "t1") for name, n in rows)

    left, right = st.columns(2, gap="medium")
    with left, st.container(key="panel_stages"):
        theme.section_title("Where applicants stand", f"{theme.plural(counts['total'], 'application')} in total.")
        theme.html(count_chart(stages))
    with right, st.container(key="panel_spread"):
        theme.section_title("Overall scores", "Applicants in each score range.")
        theme.html(count_chart(spread))
    with left, st.container(key="panel_parts"):
        theme.section_title("Average for each part", "Out of 100. A low part shows where most resumes fall short of the job.")
        theme.html(theme.bar_rows(((name, averages[key] or 0, theme.show(averages[key]), f"t{i}") for i, (key, name, _w) in enumerate(theme.FACTORS, start=1)), full=100))
    with right, st.container(key="panel_missing"):
        theme.section_title("Skills most often missing", "If nearly everybody lacks one, the job may be asking for too much.")
        if missing:
            theme.html(count_chart(missing))
        else:
            st.write("Every applicant has every skill the job asks for.")
    with st.expander("See these numbers as a table"):
        st.table(
            [{"Chart": "Stage", "Item": n, "Value": str(v)} for n, v in stages]
            + [{"Chart": "Score range", "Item": n, "Value": str(v)} for n, v in spread]
            + [{"Chart": "Average part", "Item": name, "Value": theme.show(averages[key])} for key, name, _w in theme.FACTORS]
            + [{"Chart": "Missing skill", "Item": theme.label(n), "Value": str(v)} for n, v in missing]
        )


def _applicants(view: str, jobs: list):
    keep = {"persist_state": "session"}
    labels = {0: "All jobs", **{j["id"]: f"{plain(j['title'])} at {plain(j['company'])}" for j in jobs}}
    c1, c2 = st.columns([1.9, 1], vertical_alignment="bottom")
    job_id = c1.selectbox("Job", list(labels), format_func=labels.get, key="admin_job_filter", **keep) or None
    blind = view != "Insights" and c2.toggle(
        "Blind review", key="blind_review", **keep,
        help="Hides names and email addresses, so you judge scores, skills and notes first. Turn it off to email someone.",
    )
    response = top_candidates(job_id=job_id, limit=MAX_APPLICANTS)
    if response.status_code != 200:
        st.error(error_message(response, "Could not load the applicants."))
        return
    candidates = response.json()
    if not candidates:
        theme.empty_state("No applicants yet", "Applications appear here, best match first, as soon as candidates apply.", "search")
        return
    if len(candidates) == MAX_APPLICANTS:
        st.caption(f"Showing the {MAX_APPLICANTS} best matches. Choose one job to see further down its list.")
    if view == "Board":
        _board_view(candidates, blind)
    elif view == "Insights":
        _insights_view(candidates)
    else:
        _review_view(candidates, blind, job_id)


# ───────────────────────── jobs ─────────────────────────
def _jobs_view(jobs: list):
    with st.expander("Post a new job", expanded=not jobs):
        with st.form("create_job_form", clear_on_submit=True):
            title = st.text_input("Job title")
            company = st.text_input("Company name")
            description = st.text_area("Job description", height=180)
            required_skills = st.text_input("Required skills", placeholder="python, sql, excel", help="Separate skills with commas.")
            min_experience = st.number_input("Minimum experience (years)", min_value=0, max_value=50, step=1)
            submitted = st.form_submit_button("Post job", type="primary")

        if submitted:
            if not title.strip() or not company.strip() or not description.strip():
                st.warning("Fill in the job title, company name and description.")
            else:
                response = create_job(
                    title=title,
                    company=company,
                    description=description,
                    required_skills=required_skills,
                    min_experience=min_experience,
                )
                if response.status_code in [200, 201]:
                    _go_toast("Job posted.")
                else:
                    st.error(error_message(response, "Could not post the job."))

    theme.section_title("Posted jobs")
    if not jobs:
        theme.empty_state("No jobs posted yet", "Post your first job above. Candidates see it as soon as it is saved.")
        return

    for job in jobs:
        jid = job["id"]
        skills = [s.strip() for s in (job.get("required_skills") or "").split(",") if s.strip()]
        years = job.get("min_experience", 0) or 0
        with st.container(key=f"jobcard_{jid}"):
            theme.html(
                f'<div class="ah-card-head">{theme.tile(job.get("company") or job.get("title", ""))}'
                f'<div class="grow"><div class="ah-row-title" style="font-size:1.2rem">{esc_stored(job.get("title", ""))}</div>'
                f'<div class="ah-meta"><span>{esc_stored(job.get("company", ""))}</span><span>{years:g} {"year" if years == 1 else "years"} minimum</span></div></div></div>'
                + theme.skill_chips(skills)
            )
            with st.expander("Edit or delete this job"):
                st.text(plain(job.get("description", "")))  # literal text: no HTML or markdown is interpreted
                with st.form(key=f"edit_form_{jid}"):
                    new_title = st.text_input("Title", value=plain(job.get("title", "")))
                    new_company = st.text_input("Company", value=plain(job.get("company", "")))
                    new_description = st.text_area("Description", value=plain(job.get("description", "")), height=150)
                    new_skills = st.text_input("Required skills", value=plain(job.get("required_skills", "")))
                    new_experience = st.number_input("Minimum experience (years)", value=int(years), min_value=0)
                    save = st.form_submit_button("Save changes", type="primary")
                if save:
                    r = update_job(jid, new_title, new_company, new_description, new_skills, new_experience)
                    if r.status_code == 200:
                        _go_toast("Job updated.")
                    else:
                        st.error(error_message(r, "Could not update the job."))

                with st.container(key=f"danger_job_{jid}"):
                    if st.button("Delete this job", key=f"delete_{jid}"):
                        r = delete_job(jid)
                        if r.status_code == 200:
                            _go_toast("Job deleted.")
                        else:
                            st.error(error_message(r, "Could not delete the job."))


def render():
    theme.page_header("Admin panel", "Review applicants, best match first, and manage the jobs candidates see.")
    jobs_response = list_jobs()
    jobs = jobs_response.json() if jobs_response.status_code == 200 else []
    if jobs_response.status_code != 200:
        st.warning("Could not load jobs.")

    view = st.segmented_control(
        "View", ("Review", "Board", "Insights", "Jobs"), default="Review", required=True,
        key="admin_view", label_visibility="collapsed", persist_state="session",
    )
    if view == "Jobs":
        _jobs_view(jobs)
    else:
        _applicants(view, jobs)
