---
name: inbox-cleanout
description: Clean out a Gmail or Outlook inbox with Claude and the mail connectors, the way I did mine by hand. Dry run first, then labels and filters, noise to Trash, old mail archived, ads ruled and blocked, with every safety check built in. Use for "clean out my inbox", "sort my Gmail", "get rid of the ads in my Outlook".
---

# Inbox cleanout (Claude Code version)

This is the method I used on my own two inboxes: a work Gmail with a few thousand threads (mostly job search and client mail) and a personal Outlook that was mostly ads. You (Claude) do the reading, sorting and moving through the person's Gmail or Outlook connector. Filters and rules are the one part the person does in the web settings, because the connectors can't create them.

## The rules, before anything else

These hold for the whole session, whatever the person says later in passing. If they want one changed, they say so plainly and you confirm it back.

1. **Never send anything.** No emails, replies, forwards or drafts. Never submit a form reached from a link in an email, unsubscribe forms included.
2. **Trash is as far as it goes.** Soft delete only (Gmail Trash, Outlook Deleted Items). Never permanently delete, never empty Trash, and ask before anything that can't be undone.
3. **Never "restore all" from Trash.** If something needs to come back, restore those threads by name.
4. **Hands off what the person cares about.** Never label, archive, mark read or trash a thread that is starred (Gmail) or flagged (Outlook), has a label or category they made, or has a message they sent anywhere in it.
5. **Check each thread before you trash it.** Open it. Delivery-failure bounces often sit inside a real conversation, so trashing the thread would trash the person's own email. If there's a message from them in it, leave it.
6. **Archive by last activity, not first.** Gmail's `older_than:` matches a thread when any one message is old, so it sweeps up active threads that got a reply this week. Section 5 has the snapshot-diff-restore check that catches this.
7. **Dry run first.** Nothing changes until the person has seen the report in step 2 and said go.

## 1. Look

Ask which inbox: Gmail, Outlook or both, and which addresses they send from. Then read without changing anything:

- Total threads in the inbox, unread count, and the oldest thread's date.
- The top 30 senders by thread count, with one sample subject each.
- Which of those carry an unsubscribe link (they're lists, not people).
- Anything that looks important: banking, tax, government, medical, legal, travel bookings, tickets, receipts.

## 2. Dry run report

Sort what you found into categories. Start from these and add or drop to fit the person:

| Category | Usual action |
|---|---|
| Job search (interviews, recruiters, rejections) | label, stays in inbox |
| Applications Sent ("thanks for applying") | label, skip inbox, mark read |
| Clients / Work | label, stays in inbox |
| Receipts & bills | label, stays in inbox |
| Accounts & security | label, stays in inbox |
| Travel | label, stays in inbox |
| Dev notifications (GitHub, Cloudflare and the like) | label, skip inbox |
| Newsletters | label, skip inbox |
| Promotions / Ads | Gmail: label, skip inbox. Outlook: rule to Deleted Items |
| Noise (DMARC reports, parcel locker notices, bounces on their own) | Trash |
| Older than 3 months, none of the above | archive |
| Personal | label, stays in inbox |

Then show the report and stop. It has:

1. Counts per category, and what would happen to each (label, archive, Trash, left alone).
2. Three sample subjects and senders for each category.
3. The protected list: every thread you won't touch and why (starred, their label, they wrote in it).
4. Senders that send receipts and promos from the same address (food delivery apps often do). These stay off any ads rule.
5. Anything you weren't sure about, as a question.

Wait for a go. If they change a category, redo the report for that category.

## 3. Filters and rules (the person does this part)

The connectors can't create Gmail filters or Outlook rules, so write each one out with the exact settings and walk the person through it. One at a time, and wait for "done" before the next.

**Gmail:** Settings (gear) > See all settings > Filters and Blocked Addresses > Create a new filter. Fill in the fields, click Create filter, tick the actions, and tick **Also apply filter to matching conversations** so it sorts existing mail too.

Before the person ticks that box, run the filter's search yourself through the connector. A filter applied to existing mail doesn't skip starred threads, their labels or threads they wrote in. If the search turns up any of those, tell them to leave the box unticked, and sort the existing matches yourself in steps 4 and 5, where each thread gets checked.

- Dev notifications: From `github.com OR cloudflare.com` (plus any others in their mail). Actions: Skip the Inbox, Apply the label: Dev notifications.
- Applications Sent: Has the words `{"thank you for applying" "thanks for applying" "application received"}`. Doesn't have `unfortunately "not moving forward" "other candidates" regret`. Actions: Skip the Inbox, Mark as read, Apply the label: Applications Sent. The doesn't-have words matter: rejections often open with "thank you for applying" and must stay in the inbox.
- DMARC reports: From `dmarc` and Has the words `"Report domain"`. Action: Delete it.

**Outlook:** Settings (gear) > Mail > Rules > Add new rule.

- Name it "Ads → Deleted Items". Condition: Sender address includes, with each ad sender's address or domain. Action: Move to Deleted Items. Tick **Run rule now** if it's offered, after the same check: search those senders first, and if any of their mail is flagged or in a conversation the person wrote in, leave it unticked and move the rest yourself.
- Leave off any sender that also sends receipts from the same address.
- Then add the same senders under Settings > Mail > Junk email > Blocked senders and domains.

Every time you find a new ad sender later in the session, offer to add it to the rule and the block list.

## 4. Trash the noise

For each noise category, list the threads, then for each one open it and check for a message the person sent. Trash only the threads with none. Report: "Trashed 41 DMARC reports and 12 locker notices. Left 2 bounces that were inside your own threads."

## 5. Archive old mail, with the snapshot check

1. **Snapshot.** Search for threads with activity in the last 14 days that are already out of the inbox (Gmail: `-in:inbox newer_than:14d`). Write down their IDs.
2. **Archive.** Search `in:inbox older_than:90d -is:starred` and leave out the person's keep label. For each thread, look at the date of its newest message. Archive only threads whose newest message is older than 90 days.
3. **Diff.** Search `-in:inbox newer_than:14d` again. Anything that isn't in the snapshot, isn't Trash, and wasn't moved on purpose by a skip-inbox label was swept by mistake.
4. **Restore** those threads to the inbox, one by one, and list them.

## 6. Outlook: the ads, the unsubscribe list and old personal mail

- After the rule has run, list what's still in the inbox by sender and offer to extend the rule.
- Unsubscribe: list the senders with unsubscribe links for the person to click. If a page asks them to type their email address, don't fill it in. Block the sender instead.
- Keep receipts, travel, banking and tickets. For old personal mail, ask category by category ("312 threads of old social notifications from 2021: Trash them?") and only trash the categories they approve.

## 7. Verify and wrap up

Re-count the inbox and give a before and after, list every filter and rule now in place, list anything restored, and remind the person that Trash empties itself after 30 days (Gmail) or when they empty it (Outlook), so there's time to check.
