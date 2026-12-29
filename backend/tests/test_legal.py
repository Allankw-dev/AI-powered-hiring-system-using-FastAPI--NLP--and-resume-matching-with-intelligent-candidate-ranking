"""Compliance regression tests: legal documents, honest marketing claims, consent defaults, licensing."""
import re
import unicodedata
from pathlib import Path

import pytest

from app.core.legal import LEGAL_VERSION

REPO = Path(__file__).resolve().parents[2]
LEGAL = REPO / "legal"
FRONTEND = REPO / "frontend"
STYLESHEET = FRONTEND / "assets" / "app.css"
ALLOWED_PLACEHOLDERS = {"LEGAL_VERSION", "OPERATOR_NAME", "OPERATOR_LOCATION", "CONTACT_EMAIL"}


def _is_virtual_environment(part: str) -> bool:
    name = part.casefold()
    return name in {"venv", ".venv", "env", ".env"} or name.startswith(
        ("venv-", ".venv-", "env-", ".env-")
    )


def _is_excluded_scan_path(path: Path, excluded_dirs=()) -> bool:
    excluded = {".git", "node_modules", *excluded_dirs}
    return any(part.casefold() in excluded or _is_virtual_environment(part) for part in path.parts)


def _frontend_sources():
    return [
        p for p in FRONTEND.rglob("*.py")
        if p.is_file() and not _is_excluded_scan_path(p, {"tests"})
    ]


# ───────────── policies exist and say what the law expects ─────────────
REQUIRED = {
    "privacy-policy.md": ["Who is responsible", "What we collect", "Automated scoring", "Who can see your data", "How long we keep",
                          "Your rights", "Children", "Contact", "Download my data", "Delete my account", "Anthropic", "Supabase", "Render"],
    "terms-of-service.md": ["18 or older", "Acceptable use", "Fees", "Liability", "Ending your account", "governed by the laws of Kenya", "free"],
    "cookie-policy.md": ["_streamlit_xsrf", "ah_session", "stActiveTheme", "strictly necessary", "No analytics", "Google Fonts"],
    "refund-policy.md": ["free", "nothing to refund", "before"],
}


@pytest.mark.parametrize("name,needles", REQUIRED.items())
def test_legal_documents_exist_and_cover_the_essentials(name, needles):
    text = (LEGAL / name).read_text(encoding="utf-8")
    missing = [n for n in needles if n.lower() not in text.lower()]
    assert not missing, f"{name} is missing: {missing}"


@pytest.mark.parametrize("name", REQUIRED)
def test_legal_documents_only_use_known_placeholders_and_carry_the_version(name):
    text = (LEGAL / name).read_text(encoding="utf-8")
    assert set(re.findall(r"\{\{(\w+)\}\}", text)) <= ALLOWED_PLACEHOLDERS
    assert "{{LEGAL_VERSION}}" in text and "{{CONTACT_EMAIL}}" in text  # dated, and says how to reach the operator


def test_frontend_and_backend_agree_on_the_legal_version():
    match = re.search(r'LEGAL_VERSION = "([^"]+)"', (FRONTEND / "legal_pages.py").read_text(encoding="utf-8"))
    assert match and match.group(1) == LEGAL_VERSION


def test_every_data_processor_in_the_code_is_named_in_the_privacy_policy():
    policy = (LEGAL / "privacy-policy.md").read_text(encoding="utf-8").lower()
    app_sources = (REPO / "backend" / "app").rglob("*.py")
    code = "\n".join(
        p.read_text(encoding="utf-8") for p in app_sources
        if p.is_file() and not _is_excluded_scan_path(p)
    ).lower()
    expected = {"api.anthropic.com": "anthropic", "generativelanguage.googleapis.com": "gemini", "api.resend.com": "resend", "smtp": "gmail"}
    for host, name in expected.items():
        if host in code:
            assert name in policy, f"the code talks to {host} but the privacy policy does not mention {name}"
    frontend_code = "\n".join(p.read_text(encoding="utf-8") for p in [*_frontend_sources(), STYLESHEET])
    for host in set(re.findall(r"https://([a-z0-9.-]+\.[a-z]{2,})", frontend_code)):
        if host.endswith("googleapis.com") or host.endswith("gstatic.com"):
            assert "google fonts" in policy


# ───────────── marketing claims we cannot prove must stay out ─────────────
BANNED_CLAIMS = [
    r"98\s*%", r"\b10x\b", r"500\+", r"bit secure", r"256-bit", r"free forever", r"hire better forever", r"understands context",
    r"verif\w* resume authenticity", r"high precision", r"\bmatch accuracy\b", r"military", r"100% secure", r"guaranteed",
    r"data-driven hiring decisions", r"instantly", r"24/7",
]


def test_no_unsupported_marketing_claims_in_the_frontend_or_chat_prompt():
    sources = _frontend_sources() + [REPO / "backend" / "app" / "services" / "chat_service.py"]
    hits = []
    for path in sources:
        text = path.read_text(encoding="utf-8")
        for pattern in BANNED_CLAIMS:
            for m in re.finditer(pattern, text, flags=re.IGNORECASE):
                hits.append(f"{path.relative_to(REPO)}: '{m.group(0)}'")
    assert not hits, "claims that cannot be backed up: " + "; ".join(hits)


def test_the_home_page_stats_are_facts_you_can_check():
    from app.services import ai_engine
    home = (FRONTEND / "views" / "home.py").read_text(encoding="utf-8")
    skills = next(v for n, v in vars(ai_engine).items() if n.isupper() and isinstance(v, dict) and len(v) > 50)
    assert f'stat-number">{len(skills)}<' in home, "the 'skills recognised' number no longer matches the skills list"


# ───────────── forms, nudges and dark patterns ─────────────
def test_signup_checkboxes_start_unticked_and_are_separate():
    src = (FRONTEND / "views" / "sign_up.py").read_text(encoding="utf-8")
    boxes = re.findall(r"st\.checkbox\([^\n]*\)", src)
    assert len(boxes) == 2 and all("value=False" in b for b in boxes)
    assert "Terms of Service" in boxes[0] and "18" in boxes[1]
    assert "prog-step" not in src  # no fake "almost done" progress bar on a one-step form


def test_chat_widget_has_no_fake_notification_badge_and_says_it_is_an_ai():
    src = (FRONTEND / "chat_widget.py").read_text(encoding="utf-8")
    assert "ai-notif" not in src and "aiNotifDot" not in src
    assert "AI" in src and "do not share personal details" in src


def test_account_deletion_and_data_download_are_easy_to_find_on_the_profile_page():
    src = (FRONTEND / "views" / "profile.py").read_text(encoding="utf-8")
    assert "Delete my account" in src and "Download my data" in src and "Privacy & data" in src


def test_cookie_notice_is_informational_with_balanced_buttons():
    src = (FRONTEND / "legal_pages.py").read_text(encoding="utf-8")
    assert "no tracking or advertising cookies" in src and '"Got it"' in src and "Read the cookie policy" in src


def test_cookie_config_matches_the_policy():
    """If analytics/tracking tools are ever added, the cookie policy and the notice must change first."""
    code = "\n".join(p.read_text(encoding="utf-8") for p in _frontend_sources()).lower()
    for tracker in ("googletagmanager", "google-analytics", "gtag(", "fbq(", "hotjar", "segment.com", "mixpanel", "plausible", "posthog"):
        assert tracker not in code, f"{tracker} found: update the cookie policy and ask for consent before adding trackers"


# ───────────── accessibility basics ─────────────
def test_images_have_alt_text_and_decorative_canvas_is_hidden_from_screen_readers():
    for path in _frontend_sources():
        for tag in re.findall(r"<img\b[^>]*>", path.read_text(encoding="utf-8")):
            assert "alt=" in tag, f"{path.name}: image without alt text: {tag[:60]}"
    assert 'aria-hidden="true"' in (FRONTEND / "views" / "home.py").read_text(encoding="utf-8")


def test_nothing_is_embedded_as_a_separate_page():
    """An embedded page would need its own language and title. The chat widget and board are drawn in the page itself."""
    for path in _frontend_sources():
        assert "components.v1" not in path.read_text(encoding="utf-8"), f"{path.name} uses Streamlit's retired iframe components"


def test_the_stylesheet_survives_the_sanitizer():
    """Streamlit's HTML sanitizer drops a whole <style> block when its text looks like it contains a tag."""
    assert not re.search(r"<[/!\w]", STYLESHEET.read_text(encoding="utf-8"))


def test_the_session_cookie_in_the_code_is_the_one_in_the_policy():
    src = (FRONTEND / "session.py").read_text(encoding="utf-8")
    assert 'COOKIE = "ah_session"' in src and "SameSite=Strict" in src and "Secure" in src


def test_keyboard_focus_is_never_hidden_without_a_replacement():
    css = STYLESHEET.read_text(encoding="utf-8")
    assert ":focus-visible" in css and "prefers-reduced-motion" in css


# ───────────── licensing ─────────────
def test_notices_list_the_fonts_in_use_and_every_backend_dependency():
    notices = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    fonts_used = set(re.findall(r"family=([A-Za-z0-9+]+)", STYLESHEET.read_text(encoding="utf-8")))
    assert fonts_used, "no Google Fonts families found in frontend/assets/app.css"
    for font in fonts_used:
        assert font.replace("+", " ") in notices, f"font {font} is used but not listed in THIRD_PARTY_NOTICES.md"
    assert "SIL Open Font License" in notices
    requirements = (REPO / "backend" / "requirements.txt").read_text(encoding="utf-8")
    for dep in re.findall(r"^([A-Za-z][A-Za-z0-9_.-]+)", requirements, flags=re.M):
        assert dep.lower() in notices.lower(), f"{dep} missing from THIRD_PARTY_NOTICES.md"


def test_no_image_or_font_files_are_shipped_without_a_licence_entry():
    shipped = [p for p in REPO.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".ttf", ".woff", ".woff2"}
               and p.is_file() and not _is_excluded_scan_path(p, {"screenshots"})]
    assert shipped == [], f"add a licence entry to THIRD_PARTY_NOTICES.md for: {shipped}"


def test_business_details_are_available_in_the_app():
    src = (FRONTEND / "legal_pages.py").read_text(encoding="utf-8")
    assert "OPERATOR_NAME" in src and "CONTACT_EMAIL" in src and "render_contact" in src and "Nairobi, Kenya" in src


# ───────────── links in the documentation must work on GitHub ─────────────
def github_slug(text: str) -> str:
    """The anchor GitHub generates for a heading (same rules as the github-slugger library).

    Emoji are dropped, but invisible marks such as the variation selector U+FE0F (which some emoji
    carry, for example the gear and the scales) are KEPT, which is exactly why a link like
    '#-privacy--legal' silently stops working if the heading starts with such an emoji.
    """
    out = []
    for ch in text.lower().strip():
        category = unicodedata.category(ch)
        if ch == " ":
            out.append("-")
        elif ch == "-" or category[0] in "LMN" or category == "Pc":
            out.append(ch)
    return "".join(out)


def _doc_files():
    return [
        p for p in REPO.rglob("*.md")
        if p.is_file() and not _is_excluded_scan_path(p)
    ]


def _slugs(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    slugs = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", m.group(1)).replace("`", "").replace("*", "")
            slug = github_slug(text)
            n = seen.get(slug, 0)
            seen[slug] = n + 1
            slugs.add(slug if n == 0 else f"{slug}-{n}")
    return slugs


def test_github_slug_matches_the_known_cases():
    assert github_slug("\u2728 Features") == "-features"
    assert github_slug("\U0001F510 Security") == "-security"
    assert github_slug("4. Known limitations and residual risk") == "4-known-limitations-and-residual-risk"
    # the bug: this emoji carries an invisible U+FE0F that GitHub keeps in the anchor
    assert github_slug("\u2696\ufe0f Privacy & legal") == "\ufe0f-privacy--legal"
    assert github_slug("\U0001F50F Privacy & legal") == "-privacy--legal"


def test_every_markdown_link_in_the_docs_works():
    problems = []
    for doc in _doc_files():
        text = doc.read_text(encoding="utf-8")
        rel = doc.relative_to(REPO)
        if "?nav=" in text:
            problems.append(f"{rel}: contains an app-only '?nav=' link that does nothing on GitHub")
        for target in re.findall(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)", text):
            if re.match(r"(https?:|mailto:)", target):
                continue
            path_part, _, anchor = target.partition("#")
            dest = doc if not path_part else (doc.parent / path_part).resolve()
            if not dest.exists():
                problems.append(f"{rel}: link to missing file '{path_part}'")
                continue
            if anchor and dest.is_file() and dest.suffix == ".md" and anchor not in _slugs(dest):
                problems.append(f"{rel}: '#{anchor}' is not a heading in {dest.name}")
    assert not problems, "broken links:\n  " + "\n  ".join(problems)
