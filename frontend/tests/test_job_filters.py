"""Run from the frontend/tests folder:  python test_job_filters.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import job_filters  # noqa: E402

JOBS = [
    {"id": 1, "title": "Data analyst", "company": "Kijani Foods", "required_skills": "SQL, python, sql", "min_experience": 2},
    {"id": 2, "title": "Backend developer", "company": "Mtaani Health", "required_skills": "python,docker", "min_experience": 5},
    {"id": 3, "title": "accounts assistant", "company": "Nairobi Data Co", "required_skills": None, "min_experience": None},
]
ids = lambda **kw: [j["id"] for j in job_filters.select(JOBS, **kw)]  # noqa: E731


def test_skills_are_clean_and_unique():
    assert job_filters.skills_of(JOBS[0]) == ["SQL", "python"]
    assert job_filters.skills_of(JOBS[2]) == []
    assert job_filters.all_skills(JOBS) == ["docker", "python", "sql"]


def test_search_needs_every_word_and_ignores_case():
    assert ids(query="PYTHON", sort="Newest") == [2, 1]
    assert ids(query="python mtaani") == [2]
    assert ids(query="python nairobi") == [] and len(ids(query="  ")) == 3


def test_skills_experience_saved_and_applied():
    assert ids(skills=["SQL"]) == [1]
    assert ids(max_years=0) == [3] and ids(max_years=3, sort="Newest") == [3, 1]
    assert ids(show="Saved", saved={2, 99}) == [2]
    assert ids(show="Not applied", applied={1, 2}) == [3]
    assert ids(show="Saved") == []


def test_sorting():
    assert ids(sort="Newest") == [3, 2, 1]
    assert ids(sort="Title A to Z") == [3, 2, 1]
    assert ids(sort="Best match", fit={1: 0, 2: 40.5, 3: None}) == [2, 1, 3]  # a score of 0 still beats no score


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
