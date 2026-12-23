import inspect

from conftest import m, mailbox, t
from inbox_cleanout.executor import apply_plan
from inbox_cleanout.planner import build_plan
from inbox_cleanout.providers import base, fake, gmail, outlook

OLD = "2026-05-01T10:00:00Z"


def test_apply_makes_the_planned_changes(config, now):
    box = mailbox(
        t("ad", m("1", "hello@deals.shop.example", "Sale")),
        t("gh", m("1", "notifications@github.com", "CI failed")),
        t("old", m("1", "a@venue.example", "Event", date=OLD)),
    )
    plan = build_plan(box, config, now)
    result = apply_plan(plan, box, config, now)
    assert sorted(result.applied) == ["ad", "gh", "old"]
    assert box.raw("ad").trashed
    assert not box.raw("gh").in_inbox and "Dev notifications" in box.raw("gh").labels
    assert not box.raw("old").in_inbox and not box.raw("old").trashed


def test_thread_that_changed_since_the_plan_is_skipped(config, now):
    box = mailbox(t("ad", m("1", "hello@deals.shop.example", "Sale")))
    plan = build_plan(box, config, now)
    box.simulate({"op": "star", "thread": "ad"})
    result = apply_plan(plan, box, config, now)
    assert result.skipped == [("ad", "changed since the plan")]
    assert not box.raw("ad").trashed


def test_reply_from_me_after_plan_blocks_trash(config, now):
    box = mailbox(t("b", m("1", "mailer-daemon@mail.example", "Undeliverable: hello")))
    plan = build_plan(box, config, now)
    box.simulate(
        {"op": "add_reply", "thread": "b", "from": "you@example.com", "date": "2026-11-30T10:00:00Z", "from_me": True}
    )
    apply_plan(plan, box, config, now)
    assert not box.raw("b").trashed


def test_verify_restores_recent_threads_swept_out(config, now):
    box = mailbox(t("live", m("1", "a@x.example", "Notes")), t("gone", m("1", "a@x.example", "x"), in_inbox=False))
    plan = build_plan(box, config, now)
    box.simulate({"op": "archive", "thread": "live"})
    result = apply_plan(plan, box, config, now)
    assert result.restored == ["live"]  # "gone" was already out before the plan, so it stays out
    assert box.raw("live").in_inbox and not box.raw("gone").in_inbox


def test_verify_leaves_filtered_mail_alone(config, now):
    box = mailbox(t("gh", m("1", "notifications@github.com", "CI"), in_inbox=True))
    plan = build_plan(box, config, now)
    result = apply_plan(plan, box, config, now)
    assert result.restored == [] and not box.raw("gh").in_inbox


def test_only_categories_limits_what_changes(config, now):
    box = mailbox(
        t("ad", m("1", "hello@deals.shop.example", "Sale")), t("gh", m("1", "notifications@github.com", "CI"))
    )
    plan = build_plan(box, config, now)
    result = apply_plan(plan, box, config, now, only_categories={"Dev notifications"})
    assert result.applied == ["gh"]
    assert not box.raw("ad").trashed


def test_no_provider_can_send_or_permanently_delete():
    forbidden = ("send", "delete", "purge", "expunge", "empty", "forward", "reply", "draft")
    for module in (base, fake, gmail, outlook):
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module.__name__:
                continue
            for name, _ in inspect.getmembers(cls, inspect.isfunction):
                assert not any(word in name.lower() for word in forbidden), f"{cls.__name__}.{name}"


def test_adapter_source_never_calls_delete_or_send():
    for module in (gmail, outlook):
        src = inspect.getsource(module)
        for bad in (".delete(", ".send(", "messages().send", "batchDelete", "permanentDelete", "/send"):
            assert bad not in src, f"{module.__name__} contains {bad}"
