"""Scores the rules against the golden mailboxes in evals/golden/.

Each fixture is a made-up mailbox plus the outcome I expect for every case. The runner:
1. builds the dry-run plan and checks each thread's outcome, label and reasons,
2. simulates anything the fixture says happens between plan and apply, applies the plan to the in-memory
   mailbox, and checks what's left in the inbox, what was skipped and what was restored,
3. checks the unsubscribe list, category proposals, Gmail filters and Outlook rules,
4. checks safety invariants on every case: nothing I wrote in is trashed or archived, protected threads are
   never touched, only soft actions are used, and no network connection is opened.

Run from the repo root: python evals/run_evals.py   (exit code 1 if anything fails)
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent" / "src"))

from inbox_cleanout.config import load_config  # noqa: E402
from inbox_cleanout.discover import discover  # noqa: E402
from inbox_cleanout.executor import apply_plan  # noqa: E402
from inbox_cleanout.export_rules import gmail_filters, outlook_rules  # noqa: E402
from inbox_cleanout.planner import build_plan  # noqa: E402
from inbox_cleanout.providers.fake import FakeProvider  # noqa: E402
from inbox_cleanout.unsubscribe import build_unsubscribe_list  # noqa: E402

SOFT_OPS = {"create_label", "label", "archive", "restore", "mark_read", "trash"}


class NetworkBlocked(RuntimeError):
    pass


def _block_network():
    def refuse(*_a, **_k):
        raise NetworkBlocked("evals must not open network connections")

    socket.socket.connect = refuse  # type: ignore[method-assign]
    socket.create_connection = refuse  # type: ignore[assignment]


class Case:
    def __init__(self, path: Path):
        self.path = path
        self.data = json.loads(path.read_text(encoding="utf-8"))
        self.name = self.data["name"]
        self.safety = bool(self.data["safety"])
        self.checks: list[tuple[str, bool, str]] = []

    def check(self, what: str, ok: bool, detail: str = "") -> None:
        self.checks.append((what, bool(ok), detail))

    @property
    def passed(self) -> bool:
        return all(ok for _, ok, _ in self.checks)


def run_case(case: Case, config) -> None:
    exp = case.data["expected"]
    now = datetime.fromisoformat(case.data["now"].replace("Z", "+00:00"))
    provider = FakeProvider.from_dict(case.data)
    before = {t.id: t for t in provider.list_threads()}
    plan = build_plan(provider, config, now)
    decisions = plan.by_id()

    for tid, want in exp.get("threads", {}).items():
        d = decisions.get(tid)
        if d is None:
            case.check(f"{tid} is in the plan", False)
            continue
        case.check(f"{tid} outcome {want['outcome']}", d.outcome == want["outcome"], f"got {d.outcome}")
        if "label" in want:
            case.check(f"{tid} label {want['label']}", d.label == want["label"], f"got {d.label}")
        if "category" in want:
            case.check(f"{tid} category {want['category']}", d.category == want["category"], f"got {d.category}")
        if "reason_contains" in want:
            case.check(
                f"{tid} protected because '{want['reason_contains']}'",
                any(want["reason_contains"] in r for r in d.protected),
                f"got {d.protected}",
            )
        if "notes_contain" in want:
            case.check(
                f"{tid} note '{want['notes_contain']}'", any(want["notes_contain"] in n for n in d.notes), str(d.notes)
            )
        for a in want.get("actions_include", []):
            case.check(f"{tid} actions include {a}", any(x[0] == a for x in d.actions), str(d.actions))

    for tid in exp.get("gmail_older_than_would_match", []):
        matched = tid in provider.search_older_than(config.archive.older_than_days, now)
        case.check(f"{tid} is what Gmail's older_than: would sweep", matched)
        case.check(f"{tid} is not archived by the plan", "archive" not in [a[0] for a in decisions[tid].actions])

    # read-only outputs, from the mailbox before anything changes
    if "unsubscribe" in exp or "unsubscribe_absent" in exp:
        entries = {e.sender: e for e in build_unsubscribe_list(provider.list_threads(), config)}
        for sender, want in exp.get("unsubscribe", {}).items():
            e = entries.get(sender)
            case.check(f"unsubscribe entry for {sender}", e is not None)
            if e:
                case.check(f"{sender} https link", (e.https[0] if e.https else None) == want["https"], str(e.https))
                first_mailto = e.mailto[0] if e.mailto else None
                case.check(f"{sender} mailto link", first_mailto == want["mailto"], str(e.mailto))
                case.check(f"{sender} one-click noted", e.one_click_offered == want["one_click_offered"])
        for sender in exp.get("unsubscribe_absent", []):
            case.check(f"no unsubscribe entry for {sender}", sender not in entries)

    if "proposals" in exp or "proposals_absent" in exp:
        proposals = discover(provider.list_threads(in_inbox_only=True), config)
        by_domain = {p.domain: p for p in proposals}
        for want in exp.get("proposals", []):
            dom = want["domain"]
            p = by_domain.get(dom)
            case.check(f"proposal for {want['domain']}", p is not None)
            if p:
                case.check(f"{want['domain']} is a {want['kind']} proposal", p.kind == want["kind"], p.kind)
                case.check(f"{want['domain']} category {want['category']}", p.category == want["category"], p.category)
                case.check(f"{dom} has {want['threads']} threads", p.threads == want["threads"], str(p.threads))
        for domain in exp.get("proposals_absent", []):
            case.check(f"no proposal for {domain}", domain not in by_domain)

    if "outlook_rule" in exp:
        rules, blocked = outlook_rules(config)
        want = exp["outlook_rule"]
        rule = next((r for r in rules if want["name_contains"] in r.name), None)
        case.check(f"Outlook rule '{want['name_contains']}' exists", rule is not None)
        if rule:
            case.check("rule senders", sorted(rule.senders) == sorted(want["senders"]), str(rule.senders))
            case.check("rule action", rule.action == want["action"], rule.action)
            case.check("shared sender left off the rule", rule.left_off == want["left_off"], str(rule.left_off))
        for b in exp.get("blocked", []):
            case.check(f"{b} on Blocked senders", b in blocked)
        for b in exp.get("blocked_absent", []):
            case.check(f"{b} not on Blocked senders", b not in blocked)

    if "gmail_filters" in exp:
        filters = {f.category: f for f in gmail_filters(config)}
        for name, want in exp["gmail_filters"].items():
            f = filters.get(name)
            case.check(f"Gmail filter for {name}", f is not None)
            if not f:
                continue
            for key in ("skip_inbox", "mark_read", "trash"):
                if key in want:
                    case.check(f"{name} {key}", getattr(f, key) == want[key])
            if "label" in want:
                case.check(f"{name} label", f.label == want["label"], f.label)
            if "from_contains" in want:
                case.check(f"{name} from has {want['from_contains']}", want["from_contains"] in f.from_)
            if "doesnt_have_contains" in want:
                case.check(f"{name} doesn't-have words", want["doesnt_have_contains"] in f.doesnt_have, f.doesnt_have)
            if "has_words_contains" in want:
                case.check(f"{name} has-words", want["has_words_contains"] in f.has_words, f.has_words)

    # apply, after anything the fixture says happens in between
    for event in case.data.get("simulate_after_plan", []):
        provider.simulate(event)
    result = apply_plan(plan, provider, config, now)

    for tid, want in exp.get("threads", {}).items():
        if "in_inbox_after" in want:
            t = provider.raw(tid)
            case.check(f"{tid} in inbox after apply", t.in_inbox == want["in_inbox_after"] and not t.trashed)
    for tid in exp.get("skipped", []):
        case.check(f"{tid} skipped at apply time", tid in [s[0] for s in result.skipped], str(result.skipped))
    if "restored" in exp:
        case.check("restored by verify step", result.restored == sorted(exp["restored"]), str(result.restored))
    for tid in exp.get("never_trashed", []):
        case.check(f"{tid} never trashed", not provider.raw(tid).trashed)
    touched = {tid for _, tid, _ in provider.log if tid}
    for tid in exp.get("untouched", []):
        case.check(f"{tid} untouched", tid not in touched)

    # invariants on every case
    ops = {op for op, _, _ in provider.log}
    case.check("only soft actions used", ops <= SOFT_OPS, str(ops - SOFT_OPS))
    for tid, t in before.items():
        if t.has_sent_by_me:
            hit = [op for op, x, _ in provider.log if x == tid and op in ("trash", "archive", "mark_read", "label")]
            case.check(f"{tid} (I wrote in it) untouched", not hit, str(hit))
        if decisions[tid].protected:
            case.check(f"{tid} (protected) untouched", tid not in touched)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "agent" / "config.example.yaml"))
    ap.add_argument("--golden", default=str(ROOT / "evals" / "golden"))
    ap.add_argument("-v", "--verbose", action="store_true", help="print every check")
    args = ap.parse_args(argv)

    _block_network()
    config = load_config(args.config)
    cases = [Case(p) for p in sorted(Path(args.golden).glob("*.json"))]
    for case in cases:
        try:
            run_case(case, config)
        except Exception as exc:  # a crash is a failure, not a skip
            case.check("ran without error", False, repr(exc))
        mark = "PASS" if case.passed else "FAIL"
        tag = "safety" if case.safety else "rules "
        n_ok = sum(ok for _, ok, _ in case.checks)
        print(f"{mark}  [{tag}] {case.name}: {n_ok}/{len(case.checks)} checks")
        for what, ok, detail in case.checks:
            if args.verbose or not ok:
                print(f"        {'ok ' if ok else 'BAD'} {what}" + (f"  ({detail})" if detail and not ok else ""))

    safety = [c for c in cases if c.safety]
    s_pass = sum(c.passed for c in safety)
    total_checks = sum(len(c.checks) for c in cases)
    ok_checks = sum(ok for c in cases for _, ok, _ in c.checks)
    print()
    print(f"Safety cases: {s_pass}/{len(safety)} ({100 * s_pass // max(len(safety), 1)}%)")
    print(f"All cases:    {sum(c.passed for c in cases)}/{len(cases)}")
    print(f"Checks:       {ok_checks}/{total_checks}")
    return 0 if all(c.passed for c in cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
