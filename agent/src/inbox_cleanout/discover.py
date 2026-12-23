"""Groups the mail no category caught by sender, and proposes categories for you to accept or ignore.

Proposals are suggestions only. Nothing is added to your config until you paste a proposal in.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import yaml

from .classify import classify
from .config import Config
from .models import Thread
from .safety import protection_reasons

HINTS: dict[str, list[str]] = {
    "Receipts & bills": ["receipt", "invoice", "your order", "order #", "payment", "bill", "statement"],
    "Travel": ["flight", "itinerary", "reservation", "boarding", "check-in", "hotel"],
    "Accounts & security": ["password", "sign-in", "sign in", "security alert", "verification code", "new login"],
    "Newsletters": ["newsletter", "digest", "this week in", "issue #"],
    "Promotions": ["% off", "sale", "deal", "offer", "discount", "free shipping"],
    "Dev notifications": ["build failed", "deploy", "pull request", "workflow run", "commit"],
}

_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}


def org_domain(domain: str) -> str:
    parts = domain.split(".")
    if len(parts) >= 3 and parts[-2] in _SECOND_LEVEL and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _title_from_domain(domain: str) -> str:
    return domain.split(".")[0].replace("-", " ").replace("_", " ").title()


@dataclass
class Proposal:
    kind: str  # "new" or "extend"
    category: str
    domain: str
    senders: list[str]
    threads: int
    suggested_action: str
    sample_subjects: list[str] = field(default_factory=list)

    def to_yaml(self) -> str:
        if self.kind == "extend":
            return f"# add to the '{self.category}' category's match.from_domains:\n- {self.domain}\n"
        block = [{"name": self.category, "action": self.suggested_action, "match": {"from_domains": [self.domain]}}]
        return yaml.safe_dump(block, sort_keys=False)


def _hinted_category(subjects: list[str]) -> str | None:
    scores = {}
    for name, words in HINTS.items():
        hits = sum(1 for s in subjects if any(w in s.lower() for w in words))
        if hits:
            scores[name] = hits
    if not scores:
        return None
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] * 2 >= len(subjects) else None


def discover(threads: list[Thread], config: Config) -> list[Proposal]:
    groups: dict[str, list[Thread]] = defaultdict(list)
    for t in threads:
        if not t.in_inbox or protection_reasons(t, config) or classify(t, config):
            continue
        groups[org_domain(t.incoming[0].domain)].append(t)

    existing = {c.name for c in config.categories}
    proposals = []
    for domain, members in sorted(groups.items()):
        if len(members) < config.discover_min_group:
            continue
        subjects = [m.subject for m in members]
        all_lists = all(m.incoming[0].header("List-Unsubscribe") for m in members)
        hinted = _hinted_category(subjects)
        if hinted and hinted in existing:
            kind, name = "extend", hinted
        else:
            kind, name = "new", hinted or _title_from_domain(domain)
        proposals.append(
            Proposal(
                kind=kind,
                category=name,
                domain=domain,
                senders=sorted({m.incoming[0].address for m in members}),
                threads=len(members),
                suggested_action="skip_inbox" if all_lists else "label",
                sample_subjects=subjects[:3],
            )
        )
    return sorted(proposals, key=lambda p: (-p.threads, p.domain))
