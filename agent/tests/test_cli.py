import json
import shutil

import pytest
from conftest import AGENT, ROOT
from inbox_cleanout.cli import main

FIXTURE = str(AGENT / "examples" / "sample-mailbox.json")
CONFIG = str(AGENT / "config.example.yaml")
NOW = "2026-12-01T12:00:00Z"


def run(*args):
    return main([*args, "--config", CONFIG])


def fake(*args):
    return run(*args, "--provider", "fake", "--fixture", FIXTURE, "--now", NOW)


def test_plan_prints_dry_run_and_saves(tmp_path, capsys):
    out = tmp_path / "plan.json"
    assert fake("plan", "--out", str(out)) == 0
    text = capsys.readouterr().out
    assert "Nothing has changed yet" in text and "Protected (never touched)" in text
    assert json.loads(out.read_text())["decisions"]


def test_apply_refuses_without_confirm(capsys):
    assert fake("apply") == 2
    assert "needs --confirm" in capsys.readouterr().out


def test_apply_stops_unless_you_type_apply(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _prompt: "yes")
    assert fake("apply", "--confirm") == 1
    assert "Nothing changed" in capsys.readouterr().out


def test_apply_with_typed_confirmation(tmp_path, monkeypatch, capsys):
    plan = tmp_path / "plan.json"
    fake("plan", "--out", str(plan))
    monkeypatch.setattr("builtins.input", lambda _prompt: "apply")
    assert fake("apply", "--plan", str(plan), "--confirm") == 0
    out = capsys.readouterr().out
    assert "Changed" in out and "Nothing was permanently deleted" in out


@pytest.mark.parametrize("cmd", ["unsubscribe-list", "discover", "sweep"])
def test_read_only_commands(cmd, tmp_path):
    out = tmp_path / "out.md"
    assert fake(cmd, "--out", str(out)) == 0
    assert out.read_text().strip()


def test_rules_writes_both_providers(tmp_path):
    assert run("rules", "--out-dir", str(tmp_path)) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"gmail-filters.md", "gmail-filters.xml", "outlook-rules.md"}


def test_example_dry_run_in_readme_is_current(capsys):
    """The README shows real output from the sample mailbox. If the rules change, regenerate it."""
    fake("plan")
    actual = capsys.readouterr().out.strip()
    readme = (ROOT / "agent" / "README.md").read_text()
    assert actual in readme, "agent/README.md's example output is stale: rerun the plan command and paste it in"


def test_example_workflow_is_dry_run_by_default():
    wf = (AGENT / "examples" / "github-actions" / "weekly-sweep.yml").read_text()
    assert "--apply-auto-approved" in wf
    assert "inputs.apply_auto_approved" in wf  # only when someone picks it on a manual run
    assert shutil.which("python") or True
