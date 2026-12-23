"""The safety rails. A protected thread is never labelled, archived, marked read or trashed."""

from __future__ import annotations

from .config import Config
from .models import Thread


def protection_reasons(thread: Thread, config: Config) -> list[str]:
    reasons: list[str] = []
    p = config.protect
    if p.sent_by_me and thread.has_sent_by_me:
        reasons.append("you wrote in this thread")
    if p.starred and thread.starred:
        reasons.append("starred")
    for label in thread.labels:
        if label in p.keep_labels:
            reasons.append(f"keep label: {label}")
        elif p.user_labels and label not in config.managed_labels:
            reasons.append(f"your label: {label}")
    return reasons


def can_trash(thread: Thread, config: Config) -> bool:
    return not protection_reasons(thread, config)
