"""Command line: inbox-cleanout plan | apply | unsubscribe-list | discover | sweep | rules.

Everything except `apply` (and `sweep --apply-auto-approved`) is read-only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import Config, load_config
from .discover import discover
from .executor import apply_plan
from .export_rules import (
    gmail_filters,
    gmail_filters_xml,
    gmail_instructions,
    outlook_instructions,
    outlook_rules,
)
from .planner import Plan, build_plan
from .report import render_plan
from .sweep import render_sweep, run_sweep
from .unsubscribe import build_unsubscribe_list, render_markdown

HOME = Path(os.environ.get("INBOX_CLEANOUT_HOME", Path.home() / ".config" / "inbox-cleanout"))


def _now(args) -> datetime:
    if args.now:
        return datetime.fromisoformat(args.now.replace("Z", "+00:00")).astimezone(timezone.utc)
    return datetime.now(timezone.utc)


def _provider(args, config: Config):
    if args.provider == "fake":
        from .providers.fake import FakeProvider

        if not args.fixture:
            sys.exit("--provider fake needs --fixture <mailbox.json>")
        return FakeProvider.from_file(args.fixture)
    if args.provider == "gmail":
        from .providers.gmail import GmailProvider

        return GmailProvider.connect(
            args.credentials or HOME / "gmail-credentials.json", args.token or HOME / "gmail-token.json", config.me
        )
    if args.provider == "outlook":
        from .providers.outlook import OutlookProvider

        client_id = args.client_id or os.environ.get("INBOX_CLEANOUT_OUTLOOK_CLIENT_ID")
        if not client_id:
            sys.exit("Outlook needs --client-id or INBOX_CLEANOUT_OUTLOOK_CLIENT_ID (see docs/oauth-outlook.md)")
        return OutlookProvider.connect(client_id, args.token or HOME / "outlook-token.json", config.me)
    sys.exit(f"unknown provider {args.provider}")


def _write(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"Wrote {out}")
    else:
        print(text, end="")


def cmd_plan(args) -> int:
    config = load_config(args.config)
    plan = build_plan(_provider(args, config), config, _now(args))
    print(render_plan(plan))
    if args.out:
        Path(args.out).write_text(json.dumps(plan.to_dict(), indent=2), encoding="utf-8")
        print(f"Saved the plan to {args.out}. Nothing has changed. To apply it:")
        print(f"  inbox-cleanout apply --plan {args.out} --confirm  (plus the same --provider options)")
    return 0


def cmd_apply(args) -> int:
    if not args.confirm:
        print("apply changes your mailbox, so it needs --confirm.")
        print("Run `inbox-cleanout plan --out plan.json` first, read the report, then apply that plan.")
        return 2
    config = load_config(args.config)
    provider = _provider(args, config)
    now = _now(args)
    plan = Plan.from_dict(json.loads(Path(args.plan).read_text())) if args.plan else build_plan(provider, config, now)
    print(render_plan(plan, title="About to apply"))
    if not args.yes:
        answer = input("Type apply to make these changes (anything else stops): ").strip().lower()
        if answer != "apply":
            print("Stopped. Nothing changed.")
            return 1
    result = apply_plan(plan, provider, config, now)
    print(f"Changed {len(result.applied)} thread(s). Skipped {len(result.skipped)}.")
    for tid, why in result.skipped:
        print(f"  skipped {tid}: {why}")
    if result.restored:
        print(f"Restored {len(result.restored)} recently active thread(s) to the inbox: {', '.join(result.restored)}")
    print("Nothing was permanently deleted. Trashed mail stays in Trash / Deleted Items until you empty it.")
    return 0


def cmd_unsubscribe(args) -> int:
    config = load_config(args.config)
    entries = build_unsubscribe_list(_provider(args, config).list_threads(), config)
    _write(render_markdown(entries), args.out)
    return 0


def cmd_discover(args) -> int:
    config = load_config(args.config)
    proposals = discover(_provider(args, config).list_threads(in_inbox_only=True), config)
    lines = ["Proposed categories (nothing is added until you paste one into your config)", ""]
    for p in proposals:
        verb = "Add to existing category" if p.kind == "extend" else "New category"
        lines.append(f"- {verb} '{p.category}': {p.domain}, {p.threads} threads ({', '.join(p.senders)})")
        lines += [f'    "{s}"' for s in p.sample_subjects]
        lines += ["  " + line for line in p.to_yaml().splitlines()]
        lines.append("")
    if not proposals:
        lines.append("Nothing new: every group of senders already fits a category.")
    _write("\n".join(lines) + "\n", args.out)
    return 0


def cmd_sweep(args) -> int:
    config = load_config(args.config)
    result = run_sweep(_provider(args, config), config, _now(args), apply_auto=args.apply_auto_approved)
    _write(render_sweep(result), args.out)
    return 0


def cmd_rules(args) -> int:
    config = load_config(args.config)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if args.for_ in ("gmail", "both"):
        filters = gmail_filters(config)
        (out / "gmail-filters.md").write_text(gmail_instructions(filters), encoding="utf-8")
        (out / "gmail-filters.xml").write_text(gmail_filters_xml(filters), encoding="utf-8")
    if args.for_ in ("outlook", "both"):
        rules, blocked = outlook_rules(config)
        (out / "outlook-rules.md").write_text(outlook_instructions(rules, blocked), encoding="utf-8")
    print(f"Wrote the filters and rules to {out}/. Add them yourself in the web settings; this tool doesn't.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inbox-cleanout", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, needs_mail: bool = True):
        p.add_argument("--config", default="config.yaml", help="your YAML config (start from config.example.yaml)")
        if needs_mail:
            p.add_argument("--provider", choices=["gmail", "outlook", "fake"], required=True)
            p.add_argument("--fixture", help="mailbox JSON for --provider fake")
            p.add_argument("--credentials", help="Gmail OAuth client file")
            p.add_argument("--token", help="where the sign-in token is kept (never commit it)")
            p.add_argument("--client-id", help="Outlook app (client) ID")
            p.add_argument("--now", help=argparse.SUPPRESS)
        return p

    p = common(sub.add_parser("plan", help="dry run: report what would change, change nothing"))
    p.add_argument("--out", help="save the plan as JSON for apply")
    p.set_defaults(func=cmd_plan)

    p = common(sub.add_parser("apply", help="apply a reviewed plan (needs --confirm)"))
    p.add_argument("--plan", help="the plan JSON from `plan --out`")
    p.add_argument("--confirm", action="store_true", help="yes, I read the dry run and want changes made")
    p.add_argument("--yes", action="store_true", help="skip the typed confirmation (scripts only)")
    p.set_defaults(func=cmd_apply)

    p = common(sub.add_parser("unsubscribe-list", help="list unsubscribe links for you to click yourself"))
    p.add_argument("--out")
    p.set_defaults(func=cmd_unsubscribe)

    p = common(sub.add_parser("discover", help="propose new categories from uncategorised senders"))
    p.add_argument("--out")
    p.set_defaults(func=cmd_discover)

    p = common(sub.add_parser("sweep", help="weekly report; changes only auto-approved categories if asked"))
    p.add_argument("--out")
    p.add_argument("--apply-auto-approved", action="store_true", help="apply categories marked auto_approve")
    p.set_defaults(func=cmd_sweep)

    p = common(sub.add_parser("rules", help="write Gmail filters / Outlook rules to add in the web UI"), False)
    p.add_argument("--for", dest="for_", choices=["gmail", "outlook", "both"], default="both")
    p.add_argument("--out-dir", default="rules")
    p.set_defaults(func=cmd_rules)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
