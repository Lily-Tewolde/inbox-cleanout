"""The weekly sweep: a report first, and changes only for categories you marked auto_approve."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .config import Config
from .discover import Proposal, discover
from .executor import ApplyResult, apply_plan
from .planner import OLD_MAIL, Plan, build_plan
from .report import render_plan
from .unsubscribe import UnsubscribeEntry, build_unsubscribe_list, render_markdown


@dataclass
class SweepResult:
    plan: Plan
    proposals: list[Proposal]
    unsubscribe: list[UnsubscribeEntry]
    auto_categories: set[str] = field(default_factory=set)
    applied: ApplyResult | None = None


def auto_approved(config: Config) -> set[str]:
    """Categories the sweep may change alone. One with except_any words never is, even if the config says so:
    those words mean something important can look the same (a rejection that opens with "thank you for applying").
    """
    names = {c.name for c in config.categories if c.auto_approve and not c.except_any}
    if config.sweep_auto_archive_old:
        names.add(OLD_MAIL)
    return names


def run_sweep(provider, config: Config, now: datetime, *, apply_auto: bool = False) -> SweepResult:
    plan = build_plan(provider, config, now)
    since = now - timedelta(days=config.sweep_window_days)
    recent = provider.list_threads(since=since)
    result = SweepResult(
        plan=plan,
        proposals=discover(provider.list_threads(in_inbox_only=True), config),
        unsubscribe=build_unsubscribe_list(recent, config),
        auto_categories=auto_approved(config),
    )
    if apply_auto and result.auto_categories:
        result.applied = apply_plan(plan, provider, config, now, only_categories=result.auto_categories)
    return result


def render_sweep(result: SweepResult) -> str:
    out = [render_plan(result.plan, title="Weekly sweep")]
    out.append("New sender groups (proposals, nothing added yet)")
    if not result.proposals:
        out.append("  none this week")
    for p in result.proposals:
        verb = "Add to existing category" if p.kind == "extend" else "New category"
        out.append(f"  - {verb} '{p.category}': {p.domain}, {p.threads} threads, suggested action {p.suggested_action}")
        for s in p.sample_subjects:
            out.append(f'      "{s}"')
        out.append("    Config to paste if you want it:")
        out += ["      " + line for line in p.to_yaml().splitlines()]
    out.append("")
    out.append(render_markdown(result.unsubscribe))
    if result.applied is None:
        auto = ", ".join(sorted(result.auto_categories)) or "none"
        out.append(f"Auto-approved categories: {auto}. Nothing was changed (report only).")
    else:
        a = result.applied
        out.append(
            f"Applied auto-approved categories only: {len(a.applied)} thread(s) changed, "
            f"{len(a.skipped)} skipped, {len(a.restored)} restored to the inbox."
        )
    return "\n".join(out) + "\n"
