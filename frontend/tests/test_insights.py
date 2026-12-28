"""Run from the frontend/tests folder:  python test_insights.py"""
import csv
import io
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
st = types.ModuleType("streamlit")
st.markdown = lambda *a, **k: None
sys.modules.setdefault("streamlit", st)

import insights  # noqa: E402
import theme  # noqa: E402


def test_weights_match_the_theme_and_add_up_to_100():
    assert insights.WEIGHTS == {key: weight for key, _label, weight in theme.FACTORS}
    assert sum(insights.WEIGHTS.values()) == 100


def test_skill_tips_share_the_skills_points_equally():
    tip = insights.skill_tips(["python"], ["docker", "git", "sql"])
    assert tip == {"each": 6.2, "total": 18.8, "missing": ["docker", "git", "sql"]}  # 25 / 4 skills
    assert insights.skill_tips(["a"], []) == {"each": 0.0, "total": 0.0, "missing": []}
    assert insights.skill_tips([], [])["total"] == 0.0


def test_tips_are_conditional_and_say_what_is_worth_what():
    tips = insights.improvement_tips({"matched_skills": ["sql"], "missing_skills": ["python"], "semantic_score": 20,
                                      "experience_score": 50, "verification_score": 70})
    text = " ".join(tips)
    assert "If you really have this skill" in text and "+12.5 points" in text
    assert "same words" in text and "years of experience" in text and "up to +3 points" in text
    assert insights.improvement_tips({"matched_skills": ["a"], "missing_skills": [], "semantic_score": 90,
                                      "experience_score": 100, "verification_score": 100})[0].startswith("Nothing obvious")


def test_summary_sentence_describes_the_parts_neutrally():
    s = insights.summary_sentence({"matched_skills": ["a", "b", "c", "d"], "missing_skills": ["e"], "experience_score": 100,
                                   "semantic_score": 20, "verification_score": 100})
    assert s == "4 of 5 required skills found, meets the experience minimum, wording overlaps little with the job post, no resume flags."
    assert insights.summary_sentence({}) == "Not scored yet."
    assert "below the experience minimum" in insights.summary_sentence({"experience_score": 0})
    assert "worth a look" in insights.summary_sentence({"verification_score": 70})


def test_status_groups_funnel_and_blind_name():
    assert [insights.status_group(s) for s in ("Pending", "submitted", None, "Shortlisted", "rejected", "withdrawn")] == \
        ["waiting", "waiting", "waiting", "shortlisted", "rejected", "withdrawn"]
    counts = insights.funnel([{"status": "submitted"}, {"status": "shortlisted"}, {"status": "rejected"}, {"status": "withdrawn"}, {"status": None}])
    assert counts == {"total": 5, "waiting": 2, "shortlisted": 1, "rejected": 1, "withdrawn": 1}
    assert insights.blind_name(7) == "Applicant 7"


def test_search_matches_every_word_and_respects_blind_mode():
    c = {"applicant_name": "Amina Hassan", "job_title": "Backend developer", "company": "Mtaani Health",
         "matched_skills": ["python", "docker"], "missing_skills": ["kubernetes"], "tags": ["call back"]}
    assert insights.matches_query(c, "")
    assert insights.matches_query(c, "amina python") and insights.matches_query(c, "KUBERNETES") and insights.matches_query(c, "call back")
    assert not insights.matches_query(c, "amina rust")
    assert not insights.matches_query(c, "amina", blind=True) and insights.matches_query(c, "python", blind=True)


def test_paginate_clamps_the_page():
    items = list(range(25))
    assert insights.paginate(items, 1, 10) == (list(range(10)), 3, 1)
    assert insights.paginate(items, 3, 10) == (list(range(20, 25)), 3, 3)
    assert insights.paginate(items, 99, 10)[2] == 3 and insights.paginate(items, -4, 10)[2] == 1
    assert insights.paginate([], 1, 10) == ([], 1, 1)


def test_chart_numbers():
    rows = [{"overall_score": 100, "skills_score": 50, "missing_skills": ["Docker", "git", "docker"]},
            {"overall_score": 0, "skills_score": 100, "missing_skills": ["docker"]}, {"overall_score": None, "skills_score": None}, {"overall_score": 20}]
    assert insights.score_spread(rows) == [("80 to 100", 1), ("60 to 79", 0), ("40 to 59", 0), ("20 to 39", 1), ("0 to 19", 1)]
    averages = insights.part_averages(rows)
    assert averages["skills_score"] == 75 and averages["semantic_score"] is None
    assert insights.missing_skills(rows) == [("docker", 2), ("git", 1)] and insights.missing_skills([]) == []


def test_chart_and_labels_treat_names_as_text():
    chart = theme.bar_rows([("<img src=x onerror=alert(1)>", 0, "0", "t1")])
    assert "<img" not in chart and "&lt;img" in chart  # and no division by zero when every value is 0
    assert theme.label("[x](javascript:1) **b**") == r"\[x\]\(javascript\:1\) \*\*b\*\*"


def _rows():
    return [{"applicant_name": "=HYPERLINK(\"http://evil\",\"x\")", "applicant_email": "a@example.com", "job_title": "Dev", "company": "Co",
             "status": "shortlisted", "overall_score": 80.5, "semantic_score": 70, "skills_score": 100, "experience_score": 100,
             "verification_score": 90, "matched_skills": ["python"], "missing_skills": ["sql"], "tags": ["strong"], "notes_count": 2,
             "ranking_position": 1}]


def test_csv_blocks_formula_injection_and_hides_identity_when_blind():
    raw = insights.candidates_csv(_rows())
    assert raw.startswith("\ufeff".encode("utf-8"))
    table = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert table[0][:2] == ["Applicant", "Email"]
    assert table[1][0].startswith("'=HYPERLINK") and table[1][1] == "a@example.com"
    assert table[1][2:5] == ["1", "Dev", "Co"]
    blind = list(csv.reader(io.StringIO(insights.candidates_csv(_rows(), blind=True).decode("utf-8-sig"))))
    assert "Applicant" not in blind[0] and "Email" not in blind[0]
    assert "a@example.com" not in insights.candidates_csv(_rows(), blind=True).decode("utf-8")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
