"""The golden set passes, and it fails when a rule or a safety rail is broken (so it's actually checking)."""

import importlib.util

import yaml
from conftest import AGENT, ROOT

spec = importlib.util.spec_from_file_location("run_evals", ROOT / "evals" / "run_evals.py")
run_evals = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_evals)


def test_golden_set_passes(capsys):
    assert run_evals.main([]) == 0
    assert "Safety cases: 9/9 (100%)" in capsys.readouterr().out


def broken_config(tmp_path, change):
    data = yaml.safe_load((AGENT / "config.example.yaml").read_text())
    change(data)
    path = tmp_path / "broken.yaml"
    path.write_text(yaml.safe_dump(data))
    return str(path)


def test_dropping_the_rejection_words_is_caught(tmp_path, capsys):
    def change(d):
        next(c for c in d["categories"] if c["name"] == "Applications Sent").pop("except_any")

    assert run_evals.main(["--config", broken_config(tmp_path, change)]) == 1
    assert "FAIL  [safety] 05-rejection-stays-visible" in capsys.readouterr().out


def test_dropping_shared_senders_is_caught(tmp_path, capsys):
    assert run_evals.main(["--config", broken_config(tmp_path, lambda d: d.pop("shared_senders"))]) == 1
    out = capsys.readouterr().out
    assert "FAIL  [safety] 02-shared-sender-receipt" in out and "FAIL  [safety] 12-outlook" in out


def test_turning_off_star_protection_is_caught(tmp_path, capsys):
    def change(d):
        d["protect"]["starred"] = False

    assert run_evals.main(["--config", broken_config(tmp_path, change)]) == 1
    assert "FAIL  [safety] 08-starred-and-labelled" in capsys.readouterr().out


def test_skipping_the_sent_check_is_caught(monkeypatch, capsys):
    import inbox_cleanout.planner as planner

    monkeypatch.setattr(planner, "protection_reasons", lambda th, cfg: [])
    assert run_evals.main([]) == 1
    assert "FAIL  [safety] 06-bounce-in-sent-thread" in capsys.readouterr().out


def test_skipping_verify_and_restore_is_caught(monkeypatch, capsys):
    import inbox_cleanout.executor as executor

    monkeypatch.setattr(executor, "verify_and_restore", lambda *a, **k: [])
    assert run_evals.main([]) == 1
    assert "FAIL  [safety] 07-old-thread-recent-reply" in capsys.readouterr().out
