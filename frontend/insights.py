"""Plain helpers behind the summaries, score tips, CSV export, search, paging and funnel counts.

No Streamlit in here, so every rule can be tested on its own (see tests/test_insights.py).
Weights must match backend/app/services/ai_engine.py (WEIGHTS) and theme.FACTORS; a test checks the second.
"""
import csv
import io

WEIGHTS = {"semantic_score": 45, "skills_score": 25, "experience_score": 20, "verification_score": 10}
GROUPS = ("waiting", "shortlisted", "rejected", "withdrawn")


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def status_group(status) -> str:
    """waiting (not decided yet), shortlisted, rejected or withdrawn."""
    key = str(status or "").strip().lower()
    return key if key in ("shortlisted", "rejected", "withdrawn") else "waiting"


# ───────── what would raise a candidate's score ─────────
def skill_tips(matched, missing) -> dict:
    """Each skill the job asks for is worth an equal share of the 25 points the skills part counts for."""
    matched, missing = list(matched or []), list(missing or [])
    total = len(matched) + len(missing)
    if not missing or not total:
        return {"each": 0.0, "total": 0.0, "missing": []}
    each = WEIGHTS["skills_score"] / total
    return {"each": round(each, 1), "total": round(each * len(missing), 1), "missing": missing}


def improvement_tips(app: dict) -> list[str]:
    """Honest, specific suggestions for a candidate. Every one is conditional on it being true for them."""
    tips: list[str] = []
    gap = skill_tips(app.get("matched_skills"), app.get("missing_skills"))
    if gap["missing"]:
        names = ", ".join(gap["missing"])
        many = len(gap["missing"]) > 1
        tips.append(
            f"The job asks for {names}. If you really have {'these skills' if many else 'this skill'}, add {'them' if many else 'it'} "
            f"to your resume and apply again with the new file. Each is worth about +{gap['each']:g} points (up to +{gap['total']:g})."
        )
    semantic = _num(app.get("semantic_score"))
    if semantic is not None and semantic < 50:
        tips.append("Your wording overlaps little with the job post. Where it is true, describe your work using the same words the job post uses.")
    experience = _num(app.get("experience_score"))
    if experience is not None and experience < 100:
        tips.append("The job asks for more years of experience than we found. If your resume does not show all of yours (with dates), add it.")
    verification = _num(app.get("verification_score"))
    if verification is not None and verification < 100:
        worth = round((100 - verification) * WEIGHTS["verification_score"] / 100, 1)
        tips.append(f"Our basic resume checks noticed something, such as missing contact details or very little text. Fixing it is worth up to +{worth:g} points.")
    return tips or ["Nothing obvious to improve. This resume fits the job well."]


# ───────── one plain sentence for recruiters ─────────
def summary_sentence(c: dict) -> str:
    """A neutral reading of the four parts. It describes the score; it does not judge the person."""
    matched, missing = list(c.get("matched_skills") or []), list(c.get("missing_skills") or [])
    parts = []
    if matched or missing:
        parts.append(f"{len(matched)} of {len(matched) + len(missing)} required skills found")
    exp = _num(c.get("experience_score"))
    if exp is not None:
        parts.append("meets the experience minimum" if exp >= 100 else ("is close to the experience minimum" if exp >= 50 else "is below the experience minimum"))
    sem = _num(c.get("semantic_score"))
    if sem is not None:
        parts.append("wording closely matches the job post" if sem >= 60 else ("wording partly matches the job post" if sem >= 35 else "wording overlaps little with the job post"))
    ver = _num(c.get("verification_score"))
    if ver is not None:
        parts.append("no resume flags" if ver >= 100 else "resume checks are worth a look")
    if not parts:
        return "Not scored yet."
    text = ", ".join(parts)
    return text[0].upper() + text[1:] + "."


# ───────── blind review ─────────
def blind_name(application_id) -> str:
    return f"Applicant {application_id}"


# ───────── search, paging, funnel ─────────
def matches_query(c: dict, query: str, blind: bool = False) -> bool:
    """Every word typed must appear in the name, job, skills or tags. In blind mode the name is not searchable."""
    words = (query or "").lower().split()
    if not words:
        return True
    haystack = " ".join(
        [str(c.get("job_title") or ""), str(c.get("company") or "")]
        + ([] if blind else [str(c.get("applicant_name") or "")])
        + [str(s) for s in (c.get("matched_skills") or [])]
        + [str(s) for s in (c.get("missing_skills") or [])]
        + [str(t) for t in (c.get("tags") or [])]
    ).lower()
    return all(w in haystack for w in words)


def paginate(items: list, page: int, size: int):
    """(items on this page, number of pages, the page actually used)."""
    pages = max(1, -(-len(items) // size))
    page = max(1, min(page, pages))
    return items[(page - 1) * size: page * size], pages, page


def funnel(rows: list[dict]) -> dict:
    counts = {"total": len(rows), **{g: 0 for g in GROUPS}}
    for r in rows:
        counts[status_group(r.get("status"))] += 1
    return counts


# ───────── charts for one job ─────────
def score_spread(rows: list[dict]) -> list[tuple[str, int]]:
    """How many applicants scored in each fifth of the scale, highest first."""
    counts = [0] * 5
    for r in rows:
        score = _num(r.get("overall_score"))
        if score is not None:
            counts[max(0, min(4, int(score // 20)))] += 1
    return list(zip(("0 to 19", "20 to 39", "40 to 59", "60 to 79", "80 to 100"), counts))[::-1]


def part_averages(rows: list[dict]) -> dict:
    """The average of each part over the applicants that have it (None if nobody has)."""
    out = {}
    for key in WEIGHTS:
        values = [v for v in (_num(r.get(key)) for r in rows) if v is not None]
        out[key] = round(sum(values) / len(values), 1) if values else None
    return out


def missing_skills(rows: list[dict], top: int = 8) -> list[tuple[str, int]]:
    """The required skills most applicants lack, most often missing first."""
    counts: dict[str, int] = {}
    for r in rows:
        for skill in {str(s).strip().lower() for s in (r.get("missing_skills") or []) if str(s).strip()}:
            counts[skill] = counts.get(skill, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top]


# ───────── CSV export ─────────
def _safe_cell(value) -> str:
    """Stop spreadsheet formulas: a cell that starts with = + - or @ would be run by Excel, so it gets a leading apostrophe."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def candidates_csv(rows: list[dict], blind: bool = False) -> bytes:
    """The shown applicants as a UTF-8 CSV that opens correctly in Excel. Blind mode leaves out names and emails."""
    head = ["Rank", "Job", "Company", "Status", "Overall", "Text match", "Skills", "Experience", "Consistency", "Skills found", "Skills missing", "Tags", "Notes"]
    if not blind:
        head = ["Applicant", "Email"] + head
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(head)
    for r in rows:
        line = [
            r.get("ranking_position") or "", r.get("job_title"), r.get("company"), status_group(r.get("status")),
            r.get("overall_score"), r.get("semantic_score"), r.get("skills_score"), r.get("experience_score"), r.get("verification_score"),
            "; ".join(r.get("matched_skills") or []), "; ".join(r.get("missing_skills") or []), "; ".join(r.get("tags") or []), r.get("notes_count") or 0,
        ]
        if not blind:
            line = [r.get("applicant_name"), r.get("applicant_email")] + line
        writer.writerow([_safe_cell(v) for v in line])
    return ("\ufeff" + out.getvalue()).encode("utf-8")
