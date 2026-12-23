"""The one interface every mailbox sits behind.

There is deliberately no send method and no permanent-delete method. Trash is the furthest anything goes,
and the user empties Trash themselves.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from ..models import Thread


class MailProvider(ABC):
    name: str = "base"

    @abstractmethod
    def list_threads(self, *, in_inbox_only: bool = False, since: datetime | None = None) -> list[Thread]:
        """Threads not in Trash. `since` limits to threads with any message on or after that time."""

    @abstractmethod
    def get_thread(self, thread_id: str) -> Thread:
        """A fresh copy of one thread, read right before a change so the safety checks see the latest state."""

    @abstractmethod
    def ensure_label(self, label: str) -> None:
        """Create the label (Gmail) or category (Outlook) if it doesn't exist yet."""

    @abstractmethod
    def add_label(self, thread_id: str, label: str) -> None: ...

    @abstractmethod
    def archive(self, thread_id: str) -> None:
        """Take the thread out of the inbox. Nothing is deleted."""

    @abstractmethod
    def restore_to_inbox(self, thread_id: str) -> None: ...

    @abstractmethod
    def mark_read(self, thread_id: str) -> None: ...

    @abstractmethod
    def trash(self, thread_id: str) -> None:
        """Soft delete: Gmail Trash or Outlook Deleted Items. Recoverable."""
