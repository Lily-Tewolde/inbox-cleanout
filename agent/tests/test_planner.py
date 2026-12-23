import json

from conftest import m, mailbox, t
from inbox_cleanout.planner import OLD_MAIL, Plan, build_plan

OLD = "2026-05-01T10:00:00Z"
RECENT = "2026-11-28T10:00:00Z"


def plan_for(config, now, *threads):
    return build_plan(mailbox(*threads), config, now).by_id()


def test_protected_threads_get_no_actions(config, now):
    d = plan_for(
        config,
        now,
        t("star", m("1", "hello@deals.shop.example", "Sale"), starred=True),
        t("mine", m("1", "hello@deals.shop.example", "Sale"), m("2", "you@example.com", "Re: Sale", from_me=True)),
        t("lbl", m("1", "hello@deals.shop.example", "Sale"), labels=["Taxes 2026"]),
    )
    for tid in ("star", "mine", "lbl"):
        assert d[tid].actions == [] and d[tid].outcome == "protected"
    assert "starred" in d["star"].protected
    assert "you wrote in this thread" in d["mine"].protected
    assert "your label: Taxes 2026" in d["lbl"].protected


def test_labels_this_tool_made_do_not_protect(config, now):
    d = plan_for(config, now, t("a", m("1", "hello@deals.shop.example", "Sale"), labels=["Promotions"]))
    assert d["a"].outcome == "trash"


def test_age_archive_uses_last_message_not_first(config, now):
    d = plan_for(
        config,
        now,
        t("old", m("1", "a@venue.example", "Event", date=OLD)),
        t("active", m("1", "a@venue.example", "Event", date=OLD), m("2", "a@venue.example", "Re: Event", date=RECENT)),
    )
    assert d["old"].outcome == "archive" and d["old"].category == OLD_MAIL
    assert d["active"].outcome == "keep"
    assert any("recent reply" in n for n in d["active"].notes)


def test_keep_label_is_excluded_from_archive(config, now):
    d = plan_for(config, now, t("k", m("1", "a@venue.example", "Lease", date=OLD), labels=["Keep"]))
    assert d["k"].outcome == "protected"


def test_skip_inbox_outside_inbox_only_labels(config, now):
    d = plan_for(config, now, t("gh", m("1", "notifications@github.com", "CI failed"), in_inbox=False))
    assert d["gh"].actions == [["label", "Dev notifications"]]


def test_mark_read_only_when_unread(config, now):
    ack = m("1", "careers@northwind.example", "Thank you for applying")
    d = plan_for(config, now, t("u", ack), t("r", ack, unread=False))
    assert ["mark_read"] in d["u"].actions
    assert ["mark_read"] not in d["r"].actions


def test_plan_round_trips_through_json(config, now):
    plan = build_plan(mailbox(t("a", m("1", "hello@deals.shop.example", "Sale"))), config, now)
    again = Plan.from_dict(json.loads(json.dumps(plan.to_dict())))
    assert again.to_dict() == plan.to_dict()


def test_snapshot_lists_recent_threads_already_out_of_inbox(config, now):
    plan = build_plan(
        mailbox(
            t("out", m("1", "a@x.example", "Hi"), in_inbox=False),
            t("in", m("1", "a@x.example", "Hi")),
            t("oldout", m("1", "a@x.example", "Hi", date=OLD), in_inbox=False),
        ),
        config,
        now,
    )
    assert plan.recent_out_of_inbox_before == ["out"]


def test_plan_never_changes_the_mailbox(config, now):
    box = mailbox(t("a", m("1", "hello@deals.shop.example", "Sale")), t("b", m("1", "a@v.example", "x", date=OLD)))
    build_plan(box, config, now)
    assert box.log == []
