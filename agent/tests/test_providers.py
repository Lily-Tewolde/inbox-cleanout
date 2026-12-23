"""The real adapters, against recorded-shape API responses. No network: the API clients are stand-ins."""

from inbox_cleanout.providers.gmail import GmailProvider, thread_from_api
from inbox_cleanout.providers.outlook import OutlookProvider, threads_from_graph

GMAIL_THREAD = {
    "id": "th1",
    "messages": [
        {
            "id": "a",
            "labelIds": ["INBOX", "UNREAD", "Label_7", "CATEGORY_PROMOTIONS"],
            "internalDate": "1764590400000",
            "snippet": "hi",
            "payload": {
                "headers": [
                    {"name": "From", "value": "Shop <hello@deals.shop.example>"},
                    {"name": "Subject", "value": "Sale"},
                    {"name": "List-Unsubscribe", "value": "<https://deals.shop.example/u>"},
                ]
            },
        },
        {
            "id": "b",
            "labelIds": ["SENT"],
            "internalDate": "1764676800000",
            "snippet": "no thanks",
            "payload": {
                "headers": [{"name": "From", "value": "you@example.com"}, {"name": "Subject", "value": "Re: Sale"}]
            },
        },
    ],
}


def test_gmail_thread_parse():
    th = thread_from_api(GMAIL_THREAD, {"Label_7": "Family", "INBOX": "INBOX"}, ["you@example.com"])
    assert th.labels == ["Family"] and th.in_inbox and th.unread and not th.starred
    assert th.has_sent_by_me and th.messages[1].from_me
    assert th.messages[0].header("list-unsubscribe") == "<https://deals.shop.example/u>"


class Recorder:
    """Stands in for googleapiclient's chained resource objects and records every call."""

    def __init__(self, calls, path=()):
        self.calls, self.path = calls, path

    def __getattr__(self, name):
        return Recorder(self.calls, self.path + (name,))

    def __call__(self, **kwargs):
        self.calls.append((".".join(self.path), kwargs))
        return self

    def execute(self):
        last = self.calls[-1][0]
        if last.endswith("labels.list"):
            return {"labels": [{"id": "INBOX", "name": "INBOX"}, {"id": "Label_1", "name": "Promotions"}]}
        return {}


def test_gmail_changes_use_only_modify_and_trash():
    calls = []
    g = GmailProvider(Recorder(calls), ["you@example.com"])
    g.add_label("th1", "Promotions")
    g.archive("th1")
    g.mark_read("th1")
    g.restore_to_inbox("th1")
    g.trash("th1")
    names = [c[0] for c in calls if "userId" in c[1]]
    assert set(names) == {"users.labels.list", "users.threads.modify", "users.threads.trash"}
    mods = [c[1]["body"] for c in calls if c[0] == "users.threads.modify"]
    assert mods == [
        {"addLabelIds": ["Label_1"], "removeLabelIds": []},
        {"addLabelIds": [], "removeLabelIds": ["INBOX"]},
        {"addLabelIds": [], "removeLabelIds": ["UNREAD"]},
        {"addLabelIds": ["INBOX"], "removeLabelIds": []},
    ]


FOLDERS = {"F-in": "inbox", "F-sent": "sentitems", "F-del": "deleteditems", "F-arc": "archive"}


def gmsg(mid, conv, folder, addr, date="2026-11-28T10:00:00Z", **kw):
    raw = {
        "id": mid,
        "conversationId": conv,
        "parentFolderId": folder,
        "subject": "Hi",
        "from": {"emailAddress": {"name": "X", "address": addr}},
        "receivedDateTime": date,
        "bodyPreview": "",
        "isRead": True,
        "flag": {"flagStatus": "notFlagged"},
        "categories": [],
    }
    raw.update(kw)
    return raw


def test_outlook_conversations_become_threads():
    items = [
        gmsg("1", "c1", "F-in", "hello@deals.shop.example", isRead=False, categories=["Promotions"]),
        gmsg("2", "c1", "F-sent", "you@example.com"),
        gmsg("3", "c2", "F-del", "news@news.brand.example"),
        gmsg(
            "4",
            "c3",
            "F-arc",
            "a@x.example",
            flag={"flagStatus": "flagged"},
            internetMessageHeaders=[{"name": "List-Unsubscribe", "value": "<mailto:u@x.example>"}],
        ),
    ]
    th = {t.id: t for t in threads_from_graph(items, FOLDERS, ["you@example.com"])}
    assert th["c1"].in_inbox and th["c1"].unread and th["c1"].has_sent_by_me and th["c1"].labels == ["Promotions"]
    assert th["c2"].trashed
    assert th["c3"].starred and not th["c3"].in_inbox
    assert th["c3"].messages[0].header("List-Unsubscribe") == "<mailto:u@x.example>"


class FakeGraph:
    def __init__(self, items):
        self.items = items
        self.calls = []

    def get(self, url, params=None):
        self.calls.append(("GET", url))
        if url.startswith("/me/mailFolders/"):
            name = url.rsplit("/", 1)[1]
            return {"id": {v: k for k, v in FOLDERS.items()}[name]} if name in FOLDERS.values() else {"id": "F-junk"}
        if url == "/me/outlook/masterCategories":
            return {"value": []}
        return {"value": self.items}

    def post(self, url, json):
        self.calls.append(("POST", url, json))
        return {}

    def patch(self, url, json):
        self.calls.append(("PATCH", url, json))
        return {}


def test_outlook_trash_moves_received_mail_only_and_never_deletes():
    graph = FakeGraph([gmsg("1", "c1", "F-in", "a@x.example"), gmsg("2", "c1", "F-sent", "you@example.com")])
    o = OutlookProvider(graph, ["you@example.com"])
    o.trash("c1")
    o.archive("c1")
    moves = [c for c in graph.calls if c[0] == "POST"]
    assert moves == [
        ("POST", "/me/messages/1/move", {"destinationId": "deleteditems"}),
        ("POST", "/me/messages/1/move", {"destinationId": "archive"}),
    ]
    assert all(c[0] in ("GET", "POST", "PATCH") for c in graph.calls)
