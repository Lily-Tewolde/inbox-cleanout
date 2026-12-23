from __future__ import annotations

import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parent.parent
ROOT = AGENT.parent
sys.path.insert(0, str(AGENT / "src"))

from inbox_cleanout.config import load_config  # noqa: E402
from inbox_cleanout.providers.fake import FakeProvider  # noqa: E402

NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
ME = "you@example.com"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("tests must not open network connections")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


@pytest.fixture
def config():
    return load_config(AGENT / "config.example.yaml")


@pytest.fixture
def now():
    return NOW


def mailbox(*threads, provider="gmail") -> FakeProvider:
    return FakeProvider.from_dict({"provider": provider, "me": [ME], "threads": list(threads)})


def t(tid, *messages, **kw):
    out = {"id": tid, "messages": list(messages), "in_inbox": True, "unread": True}
    out.update(kw)
    return out


def m(mid, frm, subject, date="2026-11-28T10:00:00Z", snippet="", headers=None, from_me=False):
    return {
        "id": mid,
        "from": frm,
        "subject": subject,
        "date": date,
        "snippet": snippet,
        "headers": headers or {},
        "from_me": from_me,
    }
