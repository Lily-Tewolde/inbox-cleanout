# inbox-cleanout: rules for working in this repo

This repo is public. It's the generic method for cleaning out and sorting a Gmail or Outlook inbox, in two versions. Nothing from my own mailboxes goes here.

## What's where
- `claude-code/`: the Claude Code version. The `inbox-cleanout` skill and the paste-in prompt, matching the cleanout I did by hand with the mail connectors.
- `agent/`: the upgraded agent version. The `inbox-agent` skill and prompts (cleanout and weekly sweep), plus the `inbox-cleanout` Python script (`agent/src/inbox_cleanout/`), its config example, OAuth docs, scheduling examples and unit tests.
- `evals/`: the golden mailboxes (`golden/*.json`), the runner (`run_evals.py`) and the skill walkthrough (`skill_walkthrough.md`). They cover both versions.
- `.claude-plugin/`: the plugin and marketplace manifests. Run `claude plugin validate .` after changing them or either skill.

## Never in this repo
- Real email addresses, sender names, subjects, labels, employers or clients from anyone's mail. Examples use made-up domains (`example.com`, `shop.example`). `agent/tests/test_repo.py` fails on any other address.
- OAuth client files, tokens, a real `config.yaml`, or output from a run on a real mailbox. `.gitignore` covers them; never force-add one.
- Never run anything in this repo against a real mailbox while working on it. Tests and evals use the in-memory fake.

## Safety rules the code and skills must keep
- Never send, reply, forward or draft. Never open or submit a link from an email, unsubscribe links included.
- Soft delete only. No provider gets a permanent-delete or send method; `test_executor.py` checks.
- Dry run first; `apply` needs `--confirm` and a typed `apply`. The sweep changes only `auto_approve` categories.
- Protected threads (starred, the user's labels, keep labels, anything they wrote in) are never touched.
- A change that weakens any of these needs a golden case showing why, and my explicit yes.

## Writing
- First person ("I built", "I cleaned") or neutral. **Never refer to me in the third person**, anywhere in the repo: README, docs, skills, comments, commits or PR descriptions.
- Lead with what a change means for the person using it; mechanism comes second. Plain and short.

## Commits, branches and pull requests
- Every change reaches `main` through a pull request. Branch names say what they're for (`feat/<what>`, `fix/<what>`, `docs/<what>`).
- **PR titles name the outcome and where the change sits in the work, not the mechanism.** Keep them short. A title is read in a list with no context, so if this is the PR someone should read first, say so. Mechanism goes in the body.
- **PR descriptions:** what changed and why first, then how, then how it was tested, with real numbers from `pytest` and `evals/run_evals.py`.
- CI (`.github/workflows/tests.yml`) runs ruff, the tests and the evals on every pull request. Don't merge on red.
- Don't merge or open anything public without showing me the exact text first.
