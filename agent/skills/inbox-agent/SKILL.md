---
name: inbox-agent
description: The upgraded inbox cleanout. Sorts Gmail or Outlook by a config of categories, always dry-runs first, protects starred, labelled and sent threads, builds an unsubscribe list to click yourself, proposes new categories from senders that don't fit, and runs a weekly sweep that changes only what's marked auto-approved. Use for "sort my inbox properly", "weekly inbox sweep", "what should I unsubscribe from", "set up my inbox rules".
---

# Inbox agent

The same method as the [Claude Code version](../../../claude-code/skills/inbox-cleanout/SKILL.md), built to need the person less. It keeps its rules in a config file, sorts into more categories, finds new ones on its own, and comes back every week with a report.

There are two ways to run it. Pick the one that fits before step 1:

- **With connectors** (Claude, Cowork or Claude Code with the Gmail or Outlook connector): you do every step below yourself.
- **With the script** (Claude Code with a shell, and the person has done the OAuth setup in `docs/`): run `inbox-cleanout plan`, `discover`, `unsubscribe-list`, `rules` and `sweep`, and show the person their output. The script holds the same rules as this file and has its own tests.

## Safety rails (never off)

1. Never send, reply, forward or draft. Never open or submit a link or form from an email, unsubscribe pages and one-click unsubscribe included.
2. Soft delete only: Trash or Deleted Items. Never permanently delete, never empty Trash, never "restore all".
3. Never label, archive, mark read or trash a thread that is starred or flagged, carries a label the person made (anything not in the config's categories), carries a keep label, or has a message the person sent anywhere in it. Check this on each thread right before you change it, not just in the report.
4. Archive by the date of a thread's newest message. Take the snapshot before archiving and restore after (step 5).
5. Nothing changes until the person has seen the dry run and said go, except categories their config marks `auto_approve: true`, and only during the weekly sweep.

## The config

The rules live in one YAML file in the person's folder, `inbox-rules.yaml`, in the same format as [`config.example.yaml`](../../config.example.yaml). If there isn't one, start from the example: ask for their send-from addresses and their keep label, and replace the example senders with what you find in step 1. Read the file at the start of every run. It outranks anything you remember. When the person changes their mind, change the file in the same session.

Categories are checked top to bottom and the first match wins. Sender fields are OR'd, content fields are OR'd, and a category with both needs one of each. `except_any` keeps a whole thread out of the category when any message says one of those words. `shared_senders` are addresses that send receipts and promos alike; no sender-only rule ever catches them.

## 1. Read

Read the inbox without changing anything. Count threads, unread and oldest date. Group senders. Note which messages carry a `List-Unsubscribe` header.

## 2. Dry run report

Sort every thread with the config and show the report in this shape, then stop:

```text
Dry run for gmail, <date>. Nothing has changed yet.

Summary
  Threads read: <n>
  label (stays in inbox): <n>
  label + archive: <n>
  archive (old): <n>
  move to Trash: <n>
  protected, untouched: <n>
  left as is: <n>

By category (what would change)
  <Category>: <n> thread(s), <what happens>
    - "<subject>" from <sender>      (up to 3 samples)

Protected (never touched)
  - "<subject>": <why>

Notes
  - "<subject>": kept: old thread with a recent reply
```

Then three short sections: **New categories** (step 3), **Unsubscribe list** (step 4) and **Filters and rules to add** (step 6). Ask for a go on the changes, and a yes or no on each proposed category.

## 3. Discover new categories

Take the inbox threads no category caught and that aren't protected. Group them by sender's domain (`mail.league.example` and `league.example` are one group). For each group of 3 or more (`discover.min_group_size`):

- If most subjects fit an existing category (payment, invoice, flight, password, digest, sale ...), propose adding the domain to that category.
- Otherwise propose a new category named after the sender, with action `label`, or `skip_inbox` if every message has an unsubscribe header.

Show each proposal with its thread count, 3 sample subjects and the YAML to add. Add it to the config only after a yes, then re-sort those threads in the report.

## 4. Unsubscribe list

For every sender with a `List-Unsubscribe` header, list the sender, its category, thread count, latest date, the `https://` link and the `mailto:` address. Leave out senders the person has written to, threads with their labels, and plain `http://` links. Note when a sender offers one-click unsubscribe, and say the person clicks it themselves. Flag shared senders: they should unsubscribe from marketing only, so receipts keep coming. You never open, send or POST any of these.

## 5. Apply, then verify

After the go:

1. **Snapshot**: the IDs of threads with activity in the last 14 days that are already out of the inbox.
2. For each planned thread, read it again. If it would no longer get the same action (a new reply, a star, a message from the person), skip it and say so.
3. Label, mark read, archive or trash as planned.
4. **Diff and restore**: list threads with activity in the last 14 days that are now out of the inbox. Restore any that aren't in the snapshot, weren't moved on purpose, and don't carry a skip-inbox label.
5. Report what changed, what was skipped and why, and what was restored.

## 6. Filters and rules

The connectors can't create these, so write them out for the person to add. With the script, `inbox-cleanout rules` writes them to files, including a Gmail import file.

- **Gmail**: Settings (gear) > See all settings > Filters and Blocked Addresses > Create a new filter, or Import filters with `gmail-filters.xml`. Leave "Also apply filter to matching conversations" (and "Apply new filters to existing email" on import) unticked: a filter on existing mail doesn't skip starred threads, the person's labels or threads they wrote in. Existing mail is sorted in step 5, with the checks; the filters handle new mail.
- **Outlook**: Settings (gear) > Mail > Rules > Add new rule. Leave Run rule now unticked for the same reason; step 5 already sorted existing mail. Trash categories also go under Settings > Mail > Junk email > Blocked senders and domains. Shared senders stay off both.

## 7. Weekly sweep

Set up with the person, once. Every week:

1. Sort mail from the last 7 days (`sweep.window_days`) and re-check the age archive.
2. Run discovery for new sender groups and propose filters or rules for them.
3. Update the unsubscribe list with new senders.
4. Apply only categories marked `auto_approve: true` (and the age archive if `sweep.auto_archive_old` is true), with the same re-check, snapshot and restore as step 5. Everything else waits in the report.
5. Write the report to `sweep-reports/<date>.md` in their folder and end with a two-line summary: what changed on its own, and what's waiting for a yes.

The prompt for a scheduled task is in [`prompts/weekly-sweep.md`](../../prompts/weekly-sweep.md). With the script, use `inbox-cleanout sweep` from cron, launchd or the example GitHub Actions workflow in `examples/`.
