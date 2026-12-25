"""Turns the categories into Gmail filters and Outlook rules you add in the web UI.

Neither the Gmail connector nor the Outlook connector can create filters or rules, and this tool doesn't try to
through the API either: you add them yourself, so you can see each one before it runs on new mail.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from xml.sax.saxutils import quoteattr

from .config import Category, Config

GMAIL_PATH = "Gmail on the web > Settings (gear) > See all settings > Filters and Blocked Addresses"
OUTLOOK_RULES_PATH = "Outlook on the web > Settings (gear) > Mail > Rules > Add new rule"
OUTLOOK_BLOCK_PATH = "Outlook on the web > Settings (gear) > Mail > Junk email > Blocked senders and domains > Add"


def _braced(words: list[str]) -> str:
    quoted = [f'"{w}"' if " " in w else w for w in words]
    return "{" + " ".join(quoted) + "}" if len(quoted) > 1 else (quoted[0] if quoted else "")


def _unique(items: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for item in items:
        seen.setdefault(item, None)
    return list(seen)


def _words(cat: Category) -> list[str]:
    return _unique(cat.match.subject_any + cat.match.body_any)


def _sender_terms(cat: Category) -> list[str]:
    m = cat.match
    return m.from_addresses + m.from_domains + [f"{lp}@" for lp in m.from_local_parts]


# What a sender that mostly sends ads might also send. A delete filter never touches these.
KEEP_WORDS = ["receipt", "invoice", "your order", "order confirmation", "refund", "password", "verification code"]


def may_hide(cat: Category) -> bool:
    """A filter runs on every new email with nobody reading it, so it hides mail only when that's safe.

    Words alone, or a whole domain, can catch a rejection, a receipt or a sign-in alert. Those only get a label.
    """
    m = cat.match
    if cat.action == "trash":
        return bool(_sender_terms(cat))
    return bool(m.from_addresses or m.from_local_parts) and not m.from_domains and not cat.except_any


def _doesnt_have(cat: Category) -> list[str]:
    guard = KEEP_WORDS if cat.action == "trash" and cat.match.from_domains else []
    return _unique(list(cat.except_any) + guard)


def _shared_in(cat: Category, config: Config) -> list[str]:
    from .classify import domain_matches

    out = []
    for s in config.shared_senders:
        domain = s.rpartition("@")[2]
        if s in cat.match.from_addresses or any(domain_matches(domain, d) for d in cat.match.from_domains):
            out.append(s)
    return out


@dataclass
class GmailFilter:
    category: str
    from_: str = ""
    has_words: str = ""
    doesnt_have: str = ""
    label: str = ""
    skip_inbox: bool = False
    mark_read: bool = False
    trash: bool = False

    def query(self) -> str:
        parts = []
        if self.from_:
            parts.append(f"from:({self.from_})")
        if self.has_words:
            parts.append(self.has_words)
        if self.doesnt_have:
            parts.append(f"-{{{self.doesnt_have}}}")
        return " ".join(parts)


def gmail_filters(config: Config) -> list[GmailFilter]:
    filters = []
    for cat in config.categories:
        if cat.action == "none":
            continue
        senders = _sender_terms(cat)
        words = _words(cat)
        has = _braced(words)
        shared = _shared_in(cat, config) if not words else []
        if shared:
            has = " ".join([has] + [f"-from:{s}" for s in shared]).strip()
        f = GmailFilter(
            category=cat.name,
            from_=" OR ".join(senders),
            has_words=has,
            doesnt_have=" ".join(f'"{w}"' if " " in w else w for w in _doesnt_have(cat)),
            label="" if cat.action == "trash" and may_hide(cat) else (cat.label or cat.name),
            skip_inbox=cat.action == "skip_inbox" and may_hide(cat),
            mark_read=cat.mark_read and may_hide(cat),
            trash=cat.action == "trash" and may_hide(cat),
        )
        filters.append(f)
    return filters


def gmail_filters_xml(filters: list[GmailFilter]) -> str:
    """Gmail's own filter export format, for Settings > Filters and Blocked Addresses > Import filters."""
    out = [
        "<?xml version='1.0' encoding='UTF-8'?>",
        "<feed xmlns='http://www.w3.org/2005/Atom' xmlns:apps='http://schemas.google.com/apps/2006'>",
        "<title>Mail Filters</title>",
    ]
    for f in filters:
        out.append("<entry><category term='filter'></category><title>Mail Filter</title><content></content>")
        props = [
            ("from", f.from_),
            ("hasTheWord", f.has_words),
            ("doesNotHaveTheWord", f.doesnt_have),
            ("label", f.label),
            ("shouldArchive", "true" if f.skip_inbox else ""),
            ("shouldMarkAsRead", "true" if f.mark_read else ""),
            ("shouldTrash", "true" if f.trash else ""),
        ]
        for name, value in props:
            if value:
                out.append(f"<apps:property name='{name}' value={quoteattr(value)}/>")
        out.append("</entry>")
    out.append("</feed>")
    return "\n".join(out) + "\n"


def gmail_instructions(filters: list[GmailFilter]) -> str:
    lines = [
        "# Gmail filters to add",
        "",
        f"Where: {GMAIL_PATH} > Create a new filter.",
        "For each one: fill in the fields, click Create filter, tick the actions below, then Create filter.",
        "Or import them all at once: same tab > Import filters > choose gmail-filters.xml.",
        "",
        "Leave 'Also apply filter to matching conversations' (or 'Apply new filters to existing email')",
        "unticked. A filter applied to existing mail acts on starred threads and threads you wrote in too.",
        "Sort the mail you already have with `inbox-cleanout apply`, which skips those; the filters handle new mail.",
        "",
    ]
    for i, f in enumerate(filters, 1):
        actions = []
        if f.trash:
            actions.append("Delete it (goes to Trash, recoverable for 30 days)")
        if f.skip_inbox:
            actions.append("Skip the Inbox (Archive it)")
        if f.mark_read:
            actions.append("Mark as read")
        if f.label:
            actions.append(f"Apply the label: {f.label}")
        lines += [f"## {i}. {f.category}", ""]
        if f.from_:
            lines.append(f"- From: `{f.from_}`")
        if f.has_words:
            lines.append(f"- Has the words: `{f.has_words}`")
        if f.doesnt_have:
            lines.append(f"- Doesn't have: `{f.doesnt_have}`")
        lines.append(f"- Search to check it first: `{f.query()}`")
        lines.append(f"- Actions: {'; '.join(actions)}")
        lines.append("")
    return "\n".join(lines)


@dataclass
class OutlookRule:
    name: str
    senders: list[str]
    keywords: list[str] = field(default_factory=list)
    except_words: list[str] = field(default_factory=list)
    action: str = ""
    left_off: list[str] = field(default_factory=list)


def outlook_rules(config: Config) -> tuple[list[OutlookRule], list[str]]:
    """Rules plus the blocked-senders list. Shared senders are left off both on purpose."""
    rules: list[OutlookRule] = []
    blocked: list[str] = []
    for cat in config.categories:
        if cat.action == "none":
            continue
        shared = set(_shared_in(cat, config))
        senders = [s for s in _sender_terms(cat) if s not in shared]
        keywords = _words(cat)
        if shared and not keywords:
            shared_domains = {s.rpartition("@")[2] for s in shared}
            senders = [s for s in senders if s not in shared_domains]
        if not senders and not keywords:
            continue
        hide = may_hide(cat)
        if cat.action == "trash" and hide:
            action = "Move to Deleted Items"
        elif cat.action == "skip_inbox" and hide:
            action = f"Move to folder: {cat.label}"
        else:
            action = f"Categorize: {cat.label or cat.name}"
        if cat.mark_read and hide:
            action += "; Mark as read"
        rules.append(
            OutlookRule(
                name={"trash": f"{cat.name} → Deleted Items", "skip_inbox": f"{cat.name} → {cat.label} folder"}.get(
                    cat.action if hide else "", cat.name
                ),
                senders=senders,
                keywords=keywords,
                except_words=_doesnt_have(cat),
                action=action,
                left_off=sorted(shared),
            )
        )
        if cat.action == "trash" and not keywords:
            blocked += senders
    return rules, sorted(set(blocked))


def outlook_instructions(rules: list[OutlookRule], blocked: list[str]) -> str:
    lines = [
        "# Outlook rules to add",
        "",
        f"Where: {OUTLOOK_RULES_PATH}. Leave 'Run rule now' unticked: it doesn't skip flagged mail or",
        "conversations you wrote in. `inbox-cleanout apply` sorts existing mail with those checks.",
        "",
    ]
    for i, r in enumerate(rules, 1):
        lines += [f"## {i}. {r.name}", ""]
        if r.senders:
            lines.append("- Condition: Sender address includes any of: " + ", ".join(f"`{s}`" for s in r.senders))
        if r.keywords:
            lines.append("- Condition: Subject or body includes: " + ", ".join(f"`{k}`" for k in r.keywords))
        if r.except_words:
            lines.append("- Exception: Subject or body includes: " + ", ".join(f"`{k}`" for k in r.except_words))
        lines.append(f"- Action: {r.action}")
        if r.left_off:
            lines.append("- Left off on purpose (they send receipts from the same address): " + ", ".join(r.left_off))
        lines.append("")
    lines += ["# Blocked senders and domains", "", f"Where: {OUTLOOK_BLOCK_PATH}.", ""]
    lines += ["Block a whole domain only if everything it sends is ads. Blocking stops its receipts too.", ""]
    lines += [f"- {b}" for b in blocked] or ["- none"]
    return "\n".join(lines) + "\n"
