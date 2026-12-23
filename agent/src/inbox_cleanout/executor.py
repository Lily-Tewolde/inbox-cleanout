"""Applies a reviewed plan, then verifies and restores.

Every thread is read again right before it changes. If it no longer gets the same decision (a reply came in,
it was starred, you wrote in it), it's skipped. Afterwards, any recently active thread that left the inbox
without the plan saying so goes back to the inbox.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .config import Config
from .planner import Decision, Plan, decide
from .safety import can_trash


@dataclass
class ApplyResult:
    applied: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    restored: list[str] = field(default_factory=list)


def _leaves_inbox(d: Decision) -> bool:
    return any(a[0] in ("archive", "trash") for a in d.actions)


def apply_plan(
    plan: Plan,
    provider,
    config: Config,
    now: datetime,
    *,
    only_categories: set[str] | None = None,
) -> ApplyResult:
    result = ApplyResult()
    moved: set[str] = set()

    for planned in plan.decisions:
        if not planned.actions:
            continue
        if only_categories is not None and planned.category not in only_categories:
            result.skipped.append((planned.thread_id, "category not auto-approved"))
            continue
        fresh = provider.get_thread(planned.thread_id)
        if fresh.trashed:
            result.skipped.append((planned.thread_id, "already in Trash"))
            continue
        now_decision = decide(fresh, config, now)
        if now_decision.actions != planned.actions or now_decision.protected:
            result.skipped.append((planned.thread_id, "changed since the plan"))
            continue
        for action in planned.actions:
            kind = action[0]
            if kind == "label":
                provider.ensure_label(action[1])
                provider.add_label(planned.thread_id, action[1])
            elif kind == "mark_read":
                provider.mark_read(planned.thread_id)
            elif kind == "archive":
                provider.archive(planned.thread_id)
            elif kind == "trash":
                if not can_trash(fresh, config):  # belt and braces; decide() already checked
                    result.skipped.append((planned.thread_id, "protected"))
                    break
                provider.trash(planned.thread_id)
            else:
                raise ValueError(f"unknown action {kind!r}")
        if _leaves_inbox(planned):
            moved.add(planned.thread_id)
        result.applied.append(planned.thread_id)

    result.restored = verify_and_restore(plan, provider, config, now, moved)
    return result


def verify_and_restore(plan: Plan, provider, config: Config, now: datetime, moved: set[str]) -> list[str]:
    """Diff recent threads against the snapshot taken at plan time and put back anything swept by mistake."""
    recent_cutoff = now - timedelta(days=config.protect.recent_days)
    before = set(plan.recent_out_of_inbox_before)
    # Mail your own filters or rules file away (a skip-inbox label) is meant to be out of the inbox.
    filtered_labels = {c.label for c in config.categories if c.action == "skip_inbox"}
    restored = []
    for t in provider.list_threads(since=recent_cutoff):
        if t.in_inbox or t.id in before or t.id in moved:
            continue
        if filtered_labels.intersection(t.labels):
            continue
        provider.restore_to_inbox(t.id)
        restored.append(t.id)
    return sorted(restored)
