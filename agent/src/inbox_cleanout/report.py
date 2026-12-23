"""Plain-text dry-run reports."""

from __future__ import annotations

from collections import Counter, defaultdict

from .planner import Plan

OUTCOME_WORDS = {
    "label": "label (stays in inbox)",
    "label_archive": "label + archive",
    "archive": "archive (old)",
    "trash": "move to Trash",
    "protected": "protected, untouched",
    "keep": "left as is",
}


def render_plan(plan: Plan, samples: int = 3, title: str = "Dry run") -> str:
    counts = Counter(d.outcome for d in plan.decisions)
    lines = [
        f"{title} for {plan.provider}, {plan.now[:10]}. Nothing has changed yet.",
        "",
        "Summary",
        f"  Threads read: {len(plan.decisions)}",
    ]
    for key in ("label", "label_archive", "archive", "trash", "protected", "keep"):
        lines.append(f"  {OUTCOME_WORDS[key]}: {counts.get(key, 0)}")

    by_cat: dict[str, list] = defaultdict(list)
    for d in plan.decisions:
        if d.actions:
            by_cat[d.category or "uncategorised"].append(d)
    lines += ["", "By category (what would change)"]
    if not by_cat:
        lines.append("  nothing would change")
    for cat, ds in sorted(by_cat.items()):
        outcomes = ", ".join(sorted({OUTCOME_WORDS[d.outcome] for d in ds}))
        lines.append(f"  {cat}: {len(ds)} thread(s), {outcomes}")
        for d in ds[:samples]:
            lines.append(f'    - [{d.thread_id}] "{d.subject}" from {d.sender}')

    protected = [d for d in plan.decisions if d.protected]
    lines += ["", "Protected (never touched)"]
    if not protected:
        lines.append("  none")
    for d in protected:
        lines.append(f'  - [{d.thread_id}] "{d.subject}": {"; ".join(d.protected)}')

    notes = [d for d in plan.decisions if d.notes]
    if notes:
        lines += ["", "Notes"]
        for d in notes:
            lines.append(f'  - [{d.thread_id}] "{d.subject}": {"; ".join(d.notes)}')
    lines.append("")
    return "\n".join(lines)
