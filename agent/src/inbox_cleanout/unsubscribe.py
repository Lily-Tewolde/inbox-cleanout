"""Builds a list of unsubscribe links for you to click yourself.

This module never opens a link, never sends the mailto, and never makes the one-click POST
(RFC 8058) on your behalf. It only reads the List-Unsubscribe header.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .classify import classify
from .config import Config
from .models import Thread
from .safety import protection_reasons

_LINK = re.compile(r"<\s*([^>]+?)\s*>")


def parse_list_unsubscribe(value: str) -> tuple[list[str], list[str]]:
    """Return (mailto links, https links). Plain http links are dropped: they aren't safe to click."""
    mailto, https = [], []
    for link in _LINK.findall(value or ""):
        low = link.lower()
        if low.startswith("mailto:"):
            mailto.append(link)
        elif low.startswith("https://"):
            https.append(link)
    return mailto, https


@dataclass
class UnsubscribeEntry:
    sender: str
    category: str | None
    threads: int = 0
    latest: str = ""
    sample_subject: str = ""
    mailto: list[str] = field(default_factory=list)
    https: list[str] = field(default_factory=list)
    one_click_offered: bool = False
    shared_sender: bool = False


def build_unsubscribe_list(threads: list[Thread], config: Config) -> list[UnsubscribeEntry]:
    entries: dict[str, UnsubscribeEntry] = {}
    for t in threads:
        if t.has_sent_by_me:
            continue  # someone you write to isn't a mailing list to leave
        if any(r.startswith("your label") or r.startswith("keep label") for r in protection_reasons(t, config)):
            continue
        cat = classify(t, config)
        for msg in t.incoming:
            header = msg.header("List-Unsubscribe")
            if not header:
                continue
            mailto, https = parse_list_unsubscribe(header)
            if not (mailto or https):
                continue
            e = entries.setdefault(
                msg.address, UnsubscribeEntry(sender=msg.address, category=cat.name if cat else None)
            )
            e.threads += 1
            stamp = msg.date.date().isoformat()
            if stamp >= e.latest:
                e.latest = stamp
                e.sample_subject = msg.subject
                e.mailto, e.https = mailto, https
            if msg.header("List-Unsubscribe-Post"):
                e.one_click_offered = True
            e.shared_sender = msg.address in config.shared_senders
    return sorted(entries.values(), key=lambda e: (-e.threads, e.sender))


def render_markdown(entries: list[UnsubscribeEntry]) -> str:
    lines = [
        "# Unsubscribe list",
        "",
        "Click these yourself. Nothing here was opened or sent. If a page asks you to type your email address,",
        "close it and block the sender instead.",
        "",
        "| Sender | Category | Threads | Latest | Link | Email instead |",
        "|---|---|---|---|---|---|",
    ]
    for e in entries:
        link = e.https[0] if e.https else ""
        mail = e.mailto[0] if e.mailto else ""
        note = " (also sends receipts: unsubscribe from marketing only)" if e.shared_sender else ""
        lines.append(
            f"| {e.sender}{note} | {e.category or 'uncategorised'} | {e.threads} | {e.latest} | {link} | {mail} |"
        )
    if not entries:
        lines.append("| none found | | | | | |")
    return "\n".join(lines) + "\n"
