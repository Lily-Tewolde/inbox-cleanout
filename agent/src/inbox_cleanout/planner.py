"""Builds the dry-run plan. Nothing in here changes a mailbox."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from .classify import classify
from .config import Config
from .models import Thread
from .safety import protection_reasons

OLD_MAIL = "Old mail (archive)"


@dataclass
class Decision:
    thread_id: str
    subject: str
    sender: str
    category: str | None
    actions: list[list[str]] = field(default_factory=list)  # ["label", X] | ["archive"] | ["mark_read"] | ["trash"]
    protected: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def outcome(self) -> str:
        """One word per thread, for reports and evals."""
        kinds = [a[0] for a in self.actions]
        if self.protected:
            return "protected"
        if "trash" in kinds:
            return "trash"
        if "archive" in kinds and "label" in kinds:
            return "label_archive"
        if "archive" in kinds:
            return "archive"
        if "label" in kinds:
            return "label"
        return "keep"

    @property
    def label(self) -> str | None:
        for a in self.actions:
            if a[0] == "label":
                return a[1]
        return None


@dataclass
class Plan:
    provider: str
    now: str
    decisions: list[Decision]
    recent_out_of_inbox_before: list[str]  # snapshot for the verify-and-restore step

    def to_dict(self) -> dict:
        return {
            "provider": self.provider,
            "now": self.now,
            "recent_out_of_inbox_before": self.recent_out_of_inbox_before,
            "decisions": [asdict(d) for d in self.decisions],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Plan:
        return cls(
            provider=data["provider"],
            now=data["now"],
            recent_out_of_inbox_before=list(data["recent_out_of_inbox_before"]),
            decisions=[Decision(**d) for d in data["decisions"]],
        )

    def by_id(self) -> dict[str, Decision]:
        return {d.thread_id: d for d in self.decisions}


def decide(thread: Thread, config: Config, now: datetime) -> Decision:
    cat = classify(thread, config)
    d = Decision(thread_id=thread.id, subject=thread.subject, sender=thread.sender, category=cat.name if cat else None)
    reasons = protection_reasons(thread, config)
    if reasons:
        d.protected = reasons
        return d

    recent_cutoff = now - timedelta(days=config.protect.recent_days)
    old_cutoff = now - timedelta(days=config.archive.older_than_days)

    if cat and cat.action == "trash":
        d.actions.append(["trash"])
        return d
    if cat and cat.action in ("label", "skip_inbox") and cat.label not in thread.labels:
        d.actions.append(["label", cat.label])
    if cat and cat.mark_read and thread.unread:
        d.actions.append(["mark_read"])
    if cat and cat.action == "skip_inbox" and thread.in_inbox:
        d.actions.append(["archive"])
        return d

    if not (config.archive.enabled and thread.in_inbox):
        return d
    if any(lbl in config.archive.exclude_labels for lbl in thread.labels):
        d.notes.append("excluded from the age archive by label")
        return d
    if thread.last_activity < old_cutoff:
        d.actions.append(["archive"])
        if not cat:
            d.category = OLD_MAIL
    elif thread.first_date < old_cutoff:
        # Gmail's older_than: would have swept this one. It has recent activity, so it stays.
        note = "kept: old thread with a recent reply"
        if thread.last_activity >= recent_cutoff:
            note += f" (active in the last {config.protect.recent_days} days)"
        d.notes.append(note)
    return d


def build_plan(provider, config: Config, now: datetime) -> Plan:
    threads = provider.list_threads()
    recent_cutoff = now - timedelta(days=config.protect.recent_days)
    snapshot = sorted(t.id for t in threads if not t.in_inbox and t.last_activity >= recent_cutoff)
    decisions = [decide(t, config, now) for t in threads]
    return Plan(
        provider=getattr(provider, "kind", provider.name),
        now=now.isoformat(),
        decisions=decisions,
        recent_out_of_inbox_before=snapshot,
    )
