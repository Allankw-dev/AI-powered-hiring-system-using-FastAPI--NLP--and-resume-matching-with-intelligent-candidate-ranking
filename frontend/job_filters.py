"""Searching, filtering and sorting the job list. No Streamlit in here, so every rule can be tested on its own."""

SHOW = ("All", "Saved", "Not applied")
SORTS = ("Best match", "Newest", "Title A to Z")


def skills_of(job: dict) -> list[str]:
    """The job's required skills as a clean list, without repeats."""
    seen: dict[str, str] = {}
    for skill in str(job.get("required_skills") or "").split(","):
        if skill.strip():
            seen.setdefault(skill.strip().lower(), skill.strip())
    return list(seen.values())


def all_skills(jobs: list[dict]) -> list[str]:
    return sorted({s.lower() for job in jobs for s in skills_of(job)})


def _text_matches(job: dict, query: str) -> bool:
    haystack = " ".join(str(job.get(k) or "") for k in ("title", "company", "required_skills")).lower()
    return all(word in haystack for word in query.lower().split())


def select(jobs, *, query="", skills=(), max_years=None, show="All", saved=(), applied=(), sort="Best match", fit=None) -> list[dict]:
    """The jobs to list, in order.

    skills: jobs asking for at least one of these. max_years: hide jobs that ask for more experience than this.
    saved / applied: job ids. fit: {job id: match score}; jobs without a score come last when sorting by match."""
    wanted, fit = {s.lower() for s in skills or ()}, fit or {}
    chosen = [
        job for job in jobs
        if _text_matches(job, query or "")
        and (not wanted or wanted & {s.lower() for s in skills_of(job)})
        and (max_years is None or float(job.get("min_experience") or 0) <= max_years)
        and (show != "Saved" or job["id"] in saved)
        and (show != "Not applied" or job["id"] not in applied)
    ]
    if sort == "Newest":
        return sorted(chosen, key=lambda j: -j["id"])
    if sort == "Title A to Z":
        return sorted(chosen, key=lambda j: str(j.get("title") or "").lower())
    return sorted(chosen, key=lambda j: (-(fit[j["id"]] if fit.get(j["id"]) is not None else -1), -j["id"]))
