<p align="center">
  <a href="https://github.com/Lily-Tewolde/inbox-cleanout/actions/workflows/tests.yml"><img src="https://github.com/Lily-Tewolde/inbox-cleanout/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-6D4AFF" alt="Claude Code plugin">
  <img src="https://img.shields.io/badge/Gmail%20%2B%20Outlook-555" alt="Gmail and Outlook">
  <img src="https://img.shields.io/badge/sends-nothing-2ea043" alt="Never sends email">
</p>

# Inbox cleanout

I built this after cleaning out my own two inboxes with Claude: a work Gmail with a few thousand threads of job search and client mail, and a personal Outlook that was mostly ads. It's the same method, with every mistake I nearly made turned into a safety check, so you can run it on yours.

It comes in two versions:

| | What it is | Best for | Start |
|---|---|---|---|
| **Start here: [simple version](claude-code/)** (works in the Claude app) | One prompt to paste, or a skill. Claude does the cleanout through your Gmail or Outlook connector, the way I did mine. | A one-time cleanout, no setup | [`claude-code/prompts/cleanout.md`](claude-code/prompts/cleanout.md) |
| **[Agent version](agent/)** | The upgrade: a config of categories, a dry run every time, an unsubscribe list, discovery of new categories and a weekly sweep. As a skill for Claude, or as a Python script that runs on its own. | Keeping it clean every week | [`agent/prompts/cleanout.md`](agent/prompts/cleanout.md) or [`agent/README.md`](agent/README.md) |

## Safety rules

Both versions hold these, and the tests check them:

1. **Dry run first.** Every run starts with a report of what would change. Nothing changes until you say go.
2. **Never sends anything,** and never opens or submits a link from an email. Unsubscribe links are listed for you to click.
3. **Trash only.** No permanent delete, ever. The script's Gmail scope can't permanently delete even by mistake.
4. **Hands off what you care about:** starred or flagged threads, threads with your own labels, and any thread you wrote in.
5. **Emails can't give Claude orders.** Instructions written inside a message are ignored and shown to you.
6. **Active threads stay.** Old mail is archived by its newest message, and a snapshot before archiving puts back anything active that got swept.

Two of these come straight from my own cleanout. Delivery-failure bounces were sitting inside my real conversations, so trashing them by thread would have trashed my own emails. And Gmail's `older_than:` matches a thread when any one message is old, so threads with replies from this week got archived too.

## Quickstart

**Simple version:** [turn on your email in Claude](claude-code/README.md#turn-on-your-email), paste [this prompt](claude-code/prompts/cleanout.md), read the dry run, say go. Claude shows you each Gmail filter or Outlook rule, and once you approve them it adds them in your Chrome with Claude in Chrome. No Chrome? It walks you through adding them in the web settings.

**Agent version, with Claude:** paste [this prompt](agent/prompts/cleanout.md) with a folder connected for your rules file. For the weekly sweep, paste [this one](agent/prompts/weekly-sweep.md) into a scheduled task.

**Agent version, as a script:**

You need Python 3.10 or newer.

```bash
git clone https://github.com/Lily-Tewolde/inbox-cleanout && cd inbox-cleanout
pip install "./agent[gmail]"
inbox-cleanout plan --config agent/config.example.yaml --provider fake --fixture agent/examples/sample-mailbox.json
```

That runs on a made-up mailbox. For your own, set up OAuth ([Gmail](agent/docs/oauth-gmail.md), [Outlook](agent/docs/oauth-outlook.md)) and see the [agent README](agent/README.md).

## Install

```bash
claude plugin marketplace add Lily-Tewolde/inbox-cleanout
claude plugin install inbox-cleanout@inbox-cleanout
```

Then say _clean out my inbox_ (the simple version) or _sort my inbox properly_ (the agent version).

## What it does

| Job | Simple version | Agent version |
|---|---|---|
| Dry run report: counts per category, samples, what's protected | ✓ | ✓ |
| Labels for the mail you have, filters for new mail | ✓ | ✓, plus a filter import file |
| "Thanks for applying" sorted, rejections and invites kept in the inbox | ✓ | ✓ |
| DMARC reports, locker notices and lone bounces to Trash | ✓ | ✓ |
| Archive mail older than 3 months, with snapshot and restore | ✓ | ✓ |
| Outlook ads rule to Deleted Items, plus Blocked senders | ✓ | ✓ |
| Senders that mix receipts and promos kept off the ads rule | ✓ | ✓ |
| More categories (Receipts, Accounts & security, Travel, Newsletters ...) | the defaults | in your config |
| New categories proposed from senders that don't fit | | ✓ |
| Unsubscribe list to click yourself | by hand | ✓ |
| Weekly sweep that changes only what you've auto-approved | | ✓ |

## Example dry run (excerpt)

From the sample mailbox. The full one is in the [agent README](agent/README.md#example-dry-run).

```text
Dry run for gmail, 2026-12-01. Nothing has changed yet.

Summary
  Threads read: 38
  label (stays in inbox): 4
  label + archive: 7
  archive (old): 2
  move to Trash: 7
  protected, untouched: 6
  left as is: 12

Protected (never touched)
  - [sent] "Following up on the Product role": you wrote in this thread
  - [starad] "Gift card inside": starred
  - [family] "Family plan offer": your label: Family
```

## Limits

- Neither the connectors nor the script can create filters and rules. Claude adds the ones you approve through Claude in Chrome, or you add them in the web settings.
- The script reads each thread with its own API call, so a first run on a big mailbox takes a while. It caps at 5,000 Gmail threads per run.
- The Gmail and Outlook adapters are tested against recorded API shapes, not live accounts. Run a dry run and read it before your first apply.
- The script sorts by words, so read the Applications Sent list in the dry run before you say go: an unusually worded rejection could be in it. The filters it writes only label those, so new ones stay in your inbox, and the weekly sweep never moves them without asking.
- Sorting is by sender, subject, preview text and the unsubscribe header. It doesn't read attachments or full bodies.
- Gmail OAuth apps left in Testing expire the sign-in every 7 days, so a scheduled script asks you to sign in again.

## Tested

14 golden mailboxes in [`evals/golden/`](evals/golden/), one per case, scored by [`evals/run_evals.py`](evals/run_evals.py) on every pull request, plus unit tests on an in-memory mailbox. The [skill walkthrough](evals/skill_walkthrough.md) runs both skills' steps against the same mailboxes.

---

Made by [Lily Tewolde](https://github.com/Lily-Tewolde). MIT licensed.
