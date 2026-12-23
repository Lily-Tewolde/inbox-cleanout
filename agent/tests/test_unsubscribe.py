from conftest import m, mailbox, t
from inbox_cleanout.unsubscribe import build_unsubscribe_list, parse_list_unsubscribe, render_markdown


def test_parse_header_variants():
    assert parse_list_unsubscribe("<mailto:a@x.example>, <https://x.example/u?id=1>") == (
        ["mailto:a@x.example"],
        ["https://x.example/u?id=1"],
    )
    assert parse_list_unsubscribe("<https://x.example/u>") == ([], ["https://x.example/u"])
    assert parse_list_unsubscribe("<http://insecure.example/u>") == ([], [])
    assert parse_list_unsubscribe("") == ([], [])
    assert parse_list_unsubscribe("garbage, no brackets") == ([], [])


def test_list_groups_by_sender_and_keeps_newest_links(config):
    h_old = {"List-Unsubscribe": "<https://x.example/old>"}
    h_new = {"List-Unsubscribe": "<https://x.example/new>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
    box = mailbox(
        t("1", m("a", "news@x.example", "Old", date="2026-10-01T10:00:00Z", headers=h_old)),
        t("2", m("b", "news@x.example", "New", date="2026-11-20T10:00:00Z", headers=h_new)),
    )
    [entry] = build_unsubscribe_list(box.list_threads(), config)
    assert entry.threads == 2 and entry.https == ["https://x.example/new"] and entry.one_click_offered
    assert entry.sample_subject == "New"


def test_people_i_write_to_and_my_labels_are_left_out(config):
    h = {"List-Unsubscribe": "<https://club.example/u>"}
    box = mailbox(
        t("1", m("a", "coach@club.example", "Update", headers=h), m("b", "you@example.com", "Thanks", from_me=True)),
        t("2", m("c", "news@kids.example", "Update", headers=h), labels=["Family"]),
    )
    assert build_unsubscribe_list(box.list_threads(), config) == []


def test_shared_sender_is_flagged_in_markdown(config):
    h = {"List-Unsubscribe": "<https://fooddelivery.example/u>"}
    box = mailbox(t("1", m("a", "orders@fooddelivery.example", "40% off", headers=h)))
    out = render_markdown(build_unsubscribe_list(box.list_threads(), config))
    assert "also sends receipts" in out and "https://fooddelivery.example/u" in out
    assert "Nothing here was opened or sent" in out


def test_module_has_no_way_to_open_links():
    import inbox_cleanout.unsubscribe as mod

    src = open(mod.__file__).read()
    for bad in ("urllib", "requests", "http.client", "smtplib", "webbrowser", "socket"):
        assert f"import {bad}" not in src and f"from {bad}" not in src
