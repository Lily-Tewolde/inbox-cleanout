"""Repo hygiene: no personal data, no secrets, the docs cover both versions."""

import re

from conftest import ROOT

TEXT = {".md", ".py", ".yaml", ".yml", ".json", ".toml", ".xml", ".txt", ".plist", ".cfg"}
ALLOWED_EMAIL_DOMAINS = re.compile(
    r"@([a-z0-9.-]+\.)?(example|example\.com|example\.org|example\.net|github\.com|cloudflare\.com|anthropic\.com|users\.noreply\.github\.com)$"
)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def files():
    for p in ROOT.rglob("*"):
        if ".git" in p.parts or "__pycache__" in p.parts or ".egg-info" in str(p) or ".pytest_cache" in p.parts:
            continue
        if p.is_file() and p.suffix in TEXT:
            yield p


def test_only_made_up_email_addresses():
    bad = []
    for p in files():
        for addr in EMAIL.findall(p.read_text(encoding="utf-8", errors="ignore")):
            if not ALLOWED_EMAIL_DOMAINS.search(addr.lower()):
                bad.append(f"{p.relative_to(ROOT)}: {addr}")
    assert not bad, bad


def test_tokens_and_credentials_are_ignored():
    ignore = (ROOT / ".gitignore").read_text()
    for pattern in ("*token*.json", "*credentials*.json", "client_secret*.json", "config.yaml"):
        assert pattern in ignore


def test_no_third_person_about_the_author():
    pattern = re.compile(r"\b(Lily|Tewolde)('s)?\s+(did|does|built|cleaned|uses|used|wanted|decided|added|reviewed)\b")
    hits = [str(p.relative_to(ROOT)) for p in files() if pattern.search(p.read_text(encoding="utf-8"))]
    assert not hits, hits


def test_both_versions_are_documented():
    readme = (ROOT / "README.md").read_text()
    assert "claude-code/" in readme and "agent/" in readme
    for path in (
        "claude-code/skills/inbox-cleanout/SKILL.md",
        "agent/skills/inbox-agent/SKILL.md",
        "claude-code/prompts/cleanout.md",
        "agent/prompts/cleanout.md",
        "agent/prompts/weekly-sweep.md",
    ):
        text = (ROOT / path).read_text()
        assert text.strip(), path


def test_skills_have_frontmatter():
    for path in ("claude-code/skills/inbox-cleanout/SKILL.md", "agent/skills/inbox-agent/SKILL.md"):
        text = (ROOT / path).read_text()
        assert text.startswith("---\nname: ") and "\ndescription: " in text.split("---")[1], path


def test_walkthrough_covers_every_golden_case():
    walk = (ROOT / "evals" / "skill_walkthrough.md").read_text()
    for case in (ROOT / "evals" / "golden").glob("*.json"):
        assert case.stem in walk, case.stem
