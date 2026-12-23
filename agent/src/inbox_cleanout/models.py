"""Provider-neutral mail objects. Every adapter turns its own API objects into these."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parseaddr


def parse_date(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass
class Message:
    id: str
    sender: str  # "Name <addr@domain>" or a bare address
    subject: str = ""
    date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    snippet: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    from_me: bool = False

    @property
    def address(self) -> str:
        return parseaddr(self.sender)[1].lower()

    @property
    def domain(self) -> str:
        return self.address.rpartition("@")[2]

    @property
    def local_part(self) -> str:
        return self.address.partition("@")[0]

    def header(self, name: str) -> str:
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return ""


@dataclass
class Thread:
    id: str
    messages: list[Message]
    labels: list[str] = field(default_factory=list)  # user labels / Outlook categories
    starred: bool = False  # Gmail star, Outlook flag
    in_inbox: bool = True
    unread: bool = False
    trashed: bool = False

    @property
    def last_activity(self) -> datetime:
        return max(m.date for m in self.messages)

    @property
    def first_date(self) -> datetime:
        return min(m.date for m in self.messages)

    @property
    def has_sent_by_me(self) -> bool:
        return any(m.from_me for m in self.messages)

    @property
    def incoming(self) -> list[Message]:
        return [m for m in self.messages if not m.from_me]

    @property
    def subject(self) -> str:
        return self.messages[0].subject if self.messages else ""

    @property
    def sender(self) -> str:
        inc = self.incoming
        return (inc[0] if inc else self.messages[0]).address
