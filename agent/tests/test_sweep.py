from conftest import m, mailbox, t
from inbox_cleanout.sweep import render_sweep, run_sweep


def box():
    return mailbox(
        t("gh", m("1", "notifications@github.com", "CI failed")),
        t("ad", m("1", "hello@deals.shop.example", "Sale", headers={"List-Unsubscribe": "<https://d.example/u>"})),
        *[t(f"r{i}", m(f"r{i}", "scores@rec-league.example", f"Game {i}")) for i in range(3)],
    )


def test_sweep_is_report_only_by_default(config, now):
    b = box()
    result = run_sweep(b, config, now)
    assert b.log == [] and result.applied is None
    text = render_sweep(result)
    assert "Nothing was changed (report only)" in text
    assert "New category 'Rec League'" in text
    assert "https://d.example/u" in text


def test_sweep_applies_only_auto_approved(config, now):
    b = box()
    result = run_sweep(b, config, now, apply_auto=True)
    assert result.applied.applied == ["gh"]
    assert not b.raw("ad").trashed  # Ads isn't auto-approved in the example config
    assert "Applied auto-approved categories only" in render_sweep(result)


def test_sweep_never_moves_applications_alone_even_if_approved(config, now):
    apps = next(c for c in config.categories if c.name == "Applications Sent")
    object.__setattr__(apps, "auto_approve", True)
    b = mailbox(t("rej", m("1", "jobs@contoso.example", "Thank you for applying", snippet="We went another way.")))
    result = run_sweep(b, config, now, apply_auto=True)
    assert "Applications Sent" not in result.auto_categories
    assert b.raw("rej").in_inbox and b.log == []
