"""Which category a thread belongs to. First matching category in config order wins."""

from __future__ import annotations

from .config import Category, Config, Match
from .models import Message, Thread


def domain_matches(domain: str, wanted: str) -> bool:
    return domain == wanted or domain.endswith("." + wanted)


def _has_any(text: str, needles: list[str]) -> bool:
    low = text.lower()
    return any(n.lower() in low for n in needles)


def sender_matches(m: Match, msg: Message) -> bool | None:
    """None when the match has no sender criteria."""
    if not (m.from_addresses or m.from_domains or m.from_local_parts):
        return None
    return (
        msg.address in m.from_addresses
        or any(domain_matches(msg.domain, d) for d in m.from_domains)
        or msg.local_part in m.from_local_parts
    )


def content_matches(m: Match, msg: Message) -> bool | None:
    if not (m.subject_any or m.body_any):
        return None
    return _has_any(msg.subject, m.subject_any) or _has_any(msg.snippet, m.body_any)


def message_matches(cat: Category, msg: Message, shared_senders: list[str]) -> bool:
    m = cat.match
    by_sender = sender_matches(m, msg)
    by_content = content_matches(m, msg)
    if by_sender is False or by_content is False:
        return False
    if m.has_header and not all(msg.header(h) for h in m.has_header):
        return False
    if by_content is None and msg.address in shared_senders:
        # Senders that use one address for receipts and promos are never caught by a sender-only rule,
        # or the receipts would go with the ads.
        return False
    return True


def excluded(cat: Category, thread: Thread) -> bool:
    if not cat.except_any:
        return False
    return any(_has_any(m.subject, cat.except_any) or _has_any(m.snippet, cat.except_any) for m in thread.incoming)


def classify(thread: Thread, config: Config) -> Category | None:
    incoming = thread.incoming
    if not incoming:
        return None
    for cat in config.categories:
        if any(message_matches(cat, msg, config.shared_senders) for msg in incoming) and not excluded(cat, thread):
            return cat
    return None
