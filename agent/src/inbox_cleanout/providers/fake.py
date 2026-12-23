"""An in-memory mailbox for tests, evals and trying the tool without connecting a real account.

Fixture format (JSON):
{
  "provider": "gmail" | "outlook",
  "me": ["me@example.com"],
  "now": "2026-12-01T12:00:00Z",
  "threads": [
    {"id": "t1", "labels": ["Keep"], "starred": false, "in_inbox": true, "unread": true,
     "messages": [{"id": "m1", "from": "Shop <deals@shop.example>", "subject": "...", "date": "...",
                   "snippet": "...", "headers": {"List-Unsubscribe": "<mailto:...>"}, "from_me": false}]}
  ]
}
"""

from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path

from ..models import Message, Thread, parse_date
from .base import MailProvider


def thread_from_dict(raw: dict, me: list[str]) -> Thread:
    messages = []
    for m in raw["messages"]:
        msg = Message(
            id=m["id"],
            sender=m["from"],
            subject=m.get("subject", ""),
            date=parse_date(m["date"]),
            snippet=m.get("snippet", ""),
            headers=dict(m.get("headers", {})),
            from_me=bool(m.get("from_me", False)),
        )
        if msg.address in me:
            msg.from_me = True
        messages.append(msg)
    return Thread(
        id=raw["id"],
        messages=messages,
        labels=list(raw.get("labels", [])),
        starred=bool(raw.get("starred", False)),
        in_inbox=bool(raw.get("in_inbox", True)),
        unread=bool(raw.get("unread", False)),
        trashed=bool(raw.get("trashed", False)),
    )


class FakeProvider(MailProvider):
    name = "fake"

    def __init__(self, threads: list[Thread], kind: str = "gmail"):
        self.kind = kind
        self._threads = {t.id: t for t in threads}
        self.log: list[tuple[str, str, str]] = []  # (op, thread_id, detail)
        self.labels: set[str] = {lbl for t in threads for lbl in t.labels}

    @classmethod
    def from_dict(cls, data: dict) -> FakeProvider:
        me = [a.lower() for a in data.get("me", [])]
        return cls([thread_from_dict(t, me) for t in data["threads"]], kind=data.get("provider", "gmail"))

    @classmethod
    def from_file(cls, path: str | Path) -> FakeProvider:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    # -- reading
    def list_threads(self, *, in_inbox_only: bool = False, since: datetime | None = None) -> list[Thread]:
        out = []
        for t in self._threads.values():
            if t.trashed or (in_inbox_only and not t.in_inbox):
                continue
            if since and not any(m.date >= since for m in t.messages):
                continue
            out.append(copy.deepcopy(t))
        return out

    def get_thread(self, thread_id: str) -> Thread:
        return copy.deepcopy(self._threads[thread_id])

    def search_older_than(self, days: int, now: datetime) -> list[str]:
        """Gmail's `older_than:` matches a thread when ANY message is old, even if it got a reply today."""
        cutoff = now.timestamp() - days * 86400
        return [
            t.id
            for t in self._threads.values()
            if t.in_inbox and not t.trashed and any(m.date.timestamp() < cutoff for m in t.messages)
        ]

    # -- changing
    def ensure_label(self, label: str) -> None:
        if label not in self.labels:
            self.labels.add(label)
            self.log.append(("create_label", "", label))

    def add_label(self, thread_id: str, label: str) -> None:
        t = self._threads[thread_id]
        if label not in t.labels:
            t.labels.append(label)
        self.log.append(("label", thread_id, label))

    def archive(self, thread_id: str) -> None:
        self._threads[thread_id].in_inbox = False
        self.log.append(("archive", thread_id, ""))

    def restore_to_inbox(self, thread_id: str) -> None:
        self._threads[thread_id].in_inbox = True
        self.log.append(("restore", thread_id, ""))

    def mark_read(self, thread_id: str) -> None:
        self._threads[thread_id].unread = False
        self.log.append(("mark_read", thread_id, ""))

    def trash(self, thread_id: str) -> None:
        t = self._threads[thread_id]
        t.trashed = True
        t.in_inbox = False
        self.log.append(("trash", thread_id, ""))

    # -- test helpers (not part of the provider interface)
    def simulate(self, event: dict) -> None:
        """Change the mailbox the way the outside world would between a plan and an apply."""
        op = event["op"]
        t = self._threads[event["thread"]]
        if op == "add_reply":
            t.messages.append(
                Message(
                    id=event.get("id", f"{t.id}-reply"),
                    sender=event["from"],
                    subject="Re: " + t.subject,
                    date=parse_date(event["date"]),
                    from_me=bool(event.get("from_me", False)),
                )
            )
            t.in_inbox = True
        elif op == "archive":
            t.in_inbox = False
        elif op == "star":
            t.starred = True
        else:
            raise ValueError(f"unknown simulate op {op!r}")

    def raw(self, thread_id: str) -> Thread:
        return self._threads[thread_id]
