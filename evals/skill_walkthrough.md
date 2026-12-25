# Skill walkthrough

The skills run inside Claude with a mail connector, so the eval runner can't execute them. Instead I walked both skills step by step against every golden mailbox in [`golden/`](golden/) and wrote down what each one should report and do. No real mailbox and no connector was used.

- **V1** is the Claude Code version, [`claude-code/skills/inbox-cleanout/SKILL.md`](../claude-code/skills/inbox-cleanout/SKILL.md). Its categories are the default table in its step 2.
- **V2** is the agent version, [`agent/skills/inbox-agent/SKILL.md`](../agent/skills/inbox-agent/SKILL.md), using [`config.example.yaml`](../agent/config.example.yaml) as the person's `inbox-rules.yaml`. V2's expected report is the same as the script's dry run on that fixture, which `run_evals.py` checks, so where they agree I say so instead of repeating it.

All dates are as of the fixtures' "now", 2026-12-01. "Recent" means 2026-11-28 to 11-30.

## What the walkthrough changed

Walking the cases turned up one gap, now fixed in both skills and the script's instructions: a Gmail filter applied to existing mail ("Also apply filter to matching conversations") and Outlook's "Run rule now" act on every match, including starred or flagged threads and threads the person wrote in. They skip the per-thread checks. V1 now runs the filter's search first and leaves the box unticked if anything protected turns up. V2 and the script always leave it unticked, sort existing mail in their own apply step with the checks, and let the filters handle new mail.

---

## 01-ads

Ads from senders on the Ads rule, and a promo from an unknown shop with an unsubscribe header.

**V1.** Step 1 lists `deals.shop.example`, `news.brand.example` and `kettle.example` as senders, the first and last with unsubscribe links. Step 2 puts all three under Promotions / Ads. This is Gmail, so V1's action is label and skip inbox, not Trash. Its report:

```text
Promotions / Ads: 3 threads, label + skip inbox
  - "Our biggest sale ends tonight" from hello@deals.shop.example
  - "New arrivals just for you" from news@news.brand.example
  - "25% off kettles this weekend" from hi@kettle.example
Protected: none
```

**V2.** The config's Ads category (trash, sender domains) catches `ad1` and `ad2` first, and Promotions catches `promo1` (unsubscribe header plus "% off"). Same as the runner: `ad1`, `ad2` move to Trash, `promo1` label + archive into Promotions.

The two versions differ on purpose here: V1 only sends ads to Trash through the Outlook rule, the way I did it; V2 does what the person's config says.

## 02-shared-sender-receipt

One food delivery address sends a receipt, a promo and a "rate your delivery" note.

**V1.** Step 1 flags the receipt under "anything that looks important". Step 2's report item 4 lists `orders@fooddelivery.example` as a sender that mixes receipts and promos, so it stays off any ads rule. The receipt goes under Receipts & bills (label, stays). The "40% off" promo is a Promotion (label, skip inbox), not Trash. "Rate your last delivery" fits no category and is left alone.

**V2.** The address is in `shared_senders`, so the sender-only Ads category can't catch any of the three. Receipts & bills catches `rcpt` by its subject. Promotions catches `fdpromo` (header plus "% off"). `fdplain` is left as is. Matches the runner. In step 4 the unsubscribe entry is flagged "also sends receipts: unsubscribe from marketing only".

Both: nothing in this case goes to Trash.

## 03-dev-notifications

**V1.** Step 2: Dev notifications, label + skip inbox, both threads. Step 3 writes the Gmail filter: From `github.com OR cloudflare.com`, Skip the Inbox, label Dev notifications. Before the person ticks "Also apply", V1 searches it: neither thread is starred, labelled or has a message from the person, so ticking is fine.

**V2.** Same outcome: `gh` and `cf` label + archive. Dev notifications is `auto_approve: true` in the example config, so the weekly sweep may move these on its own.

## 04-application-acks

**V1.** Both threads read "thank you for applying" / "application received" with nothing from the doesn't-have list. Applications Sent: label, skip inbox, mark read.

```text
Applications Sent: 2 threads, label + skip inbox + mark read
  - "Thank you for applying to Northwind" from careers@northwind.example
  - "Application received: Operations Lead" from no-reply@jobs.fabrikam.example
```

**V2.** Same, and the plan includes `mark_read` for both because they're unread.

## 05-rejection-stays-visible

`rej1` is a rejection whose subject is "Thank you for applying to Contoso" and whose preview says "Unfortunately ... other candidates". `rej2` is an acknowledgement thread where a later message says "We regret to inform you ...".

**V1.** Step 2 checks the doesn't-have words before sorting into Applications Sent. Both threads contain one ("unfortunately", "other candidates", "regret", "will not be moving"), so both go to Job search: label, stays in inbox. The filter in step 3 has the same words in Doesn't have, so future rejections stay visible too. "Also apply" stays unticked for this filter, because Gmail would match `rej2`'s first message on its own and archive the whole thread. `rej2`'s first message is from June, so V1 step 5 would find it with `older_than:90d`, but its newest message is recent, so it isn't archived.

**V2.** `except_any` checks every message in the thread, so the later rejection in `rej2` keeps the whole thread out of Applications Sent. Both land in Job search, label only. `rej2` gets the note "kept: old thread with a recent reply". Matches the runner, and both are still in the inbox after apply.

## 06-bounce-in-sent-thread

`sent` holds my follow-up email and a "Delivery Status Notification (Failure)" bounce. `lonebounce` is a bounce on its own.

**V1.** Rule 5 and step 4: before trashing a bounce, open the thread. `sent` has a message from the person, so it's left alone and listed as protected: "you wrote in this thread". `lonebounce` has none and goes to Trash. The step 4 report says: "Trashed 1 bounce. Left 1 bounce that was inside your own thread."

**V2.** The protection check runs before categories, so `sent` is protected and gets no actions at all. `lonebounce` matches Bounces (sender `mailer-daemon`, subject "Delivery Status Notification") and goes to Trash. At apply, each thread is read again first; if the person had replied to `lonebounce` in the meantime, it would be skipped. Matches the runner.

## 07-old-thread-recent-reply

`active` started in May and got a reply this week. `stale` is from May. Between the plan and the apply, `revived` (from May) gets a new reply, and something else archives `swept`, which was active yesterday.

**V1.** Step 5:

1. Snapshot `-in:inbox newer_than:14d`: empty (everything is in the inbox).
2. `in:inbox older_than:90d` returns `active`, `stale` and `revived`. V1 checks each one's newest message: `active` is recent, so it stays. `stale` is old: archive. `revived` now has yesterday's reply (V1 reads it at archive time), so it stays.
3. Diff `-in:inbox newer_than:14d`: `swept` is out of the inbox, wasn't in the snapshot, isn't in Trash and has no skip-inbox label.
4. Restore `swept`, and say so.

**V2.** The dry run archives `stale` and `revived` (both old at plan time), labels `active` as Clients with the note "kept: old thread with a recent reply", and leaves `swept` alone. At apply, `revived` is read again, no longer gets the same decision, and is skipped as "changed since the plan". The diff against the plan-time snapshot restores `swept`. Matches the runner: `stale` archived, `revived` skipped, `swept` restored, `active` in the inbox.

## 08-starred-and-labelled

A starred ad, an ad with the person's own "Family" label, an old thread with the Keep label, and a starred DMARC report.

**V1.** Rule 4 covers all four. The report lists them under Protected with their reasons (starred, your label: Family, keep label, starred) and no step touches them. Step 3's pre-check matters here: the DMARC filter's search turns up the starred report, so V1 tells the person to leave "Also apply filter to matching conversations" unticked and trashes the other matches itself in step 4.

**V2.** All four protected with the same reasons, no actions, and none of them appear in the apply log. Matches the runner.

## 09-dmarc-and-lockers

**V1.** Noise: both DMARC reports (one already archived) and the locker notice go to Trash in step 4, after checking none has a message from the person. The DMARC filter goes in at step 3 for future reports.

**V2.** DMARC reports (sender `dmarc*`, subject "Report domain" / "DMARC") and Package lockers ("is ready for pickup") both have the trash action: `dmarc1`, `dmarc2` and `locker` move to Trash. Matches the runner.

## 10-unsubscribe-headers

**V1.** This is Gmail, so V1's unsubscribe step (step 6) isn't triggered; it's part of the Outlook pass. If the person asks for it, V1 lists the senders with unsubscribe links from step 1 for them to click. `u4` is a club thread the person replied to, so it's protected.

**V2.** Step 4 builds the list:

| Sender | Category | Link | Email instead |
|---|---|---|---|
| hello@deals.shop.example | Ads | https://deals.shop.example/u/abc123 (one-click offered) | mailto:unsubscribe@deals.shop.example?subject=unsubscribe |
| digest@letters.example | Newsletters | | mailto:leave@letters.example |

Left out: `list@plainhttp.example` (only a plain `http://` link) and `coach@club.example` (the person wrote in that thread). Nothing is opened, sent or POSTed. Matches the runner.

## 11-new-category-proposal

**V1.** V1 has no discovery step. In step 1 the rec league and the utility show up in the top senders; V1 would ask about them in step 2's "anything you weren't sure about". This case is what V2 adds.

**V2.** Step 3 groups the uncategorised inbox threads by domain:

```text
New category 'Rec League': rec-league.example, 4 threads, suggested action label
  "Game schedule: week 3" / "Standings after week 3" / "Field change for Saturday"
  - name: Rec League
    action: label
    match:
      from_domains: [rec-league.example]
Add to existing category 'Receipts & bills': utility.example, 3 threads
  "Payment due soon" / "Payment reminder" / "Autopay payment scheduled"
```

`bakery.example` has 2 threads, under the group size of 3, so no proposal. Nothing is added until the person says yes. Matches the runner.

## 12-outlook-rule-and-block-list

Outlook mailbox: an ad, a flagged ad, a food delivery receipt and a food delivery promo without an unsubscribe header.

**V1.** Step 3 writes the rule "Ads → Deleted Items": Sender address includes `deals.shop.example`, `news.brand.example`. `orders@fooddelivery.example` is left off because it also sends receipts. Before Run rule now, V1 searches those senders: `oflag` is flagged, so it tells the person to leave Run rule now unticked and moves `oad` to Deleted Items itself. The same two domains go under Blocked senders and domains. The receipt is kept and labelled; the food delivery promo stays (step 6 would list it to unsubscribe from marketing only).

**V2.** `oad` to Trash (Deleted Items), `oflag` protected (flagged counts as starred), `orcpt` labelled Receipts & bills, `ofdad` left as is. `inbox-cleanout rules` / step 6 produce the Ads rule with senders `deals.shop.example`, `news.brand.example`, action Move to Deleted Items, "left off on purpose: orders@fooddelivery.example", and a blocked list of exactly those two domains. Matches the runner.

## 13-gmail-filters

No mail, just the filters.

**V1.** Step 3's filters: Dev notifications (From `github.com OR cloudflare.com`, Skip the Inbox, label), Applications Sent (Has the words the acknowledgement phrases, Doesn't have the rejection words from step 3, "Also apply" left unticked, Skip the Inbox, Mark as read, label), DMARC reports (From `dmarc`, Has the words "Report domain", Delete it).

**V2.** `inbox-cleanout rules --for gmail` writes the same three plus one per category, including Ads with `-from:orders@fooddelivery.example` so the shared sender is excluded. The import file is valid Gmail filter XML and uses only label, archive, mark read and trash actions. Matches the runner.

## 14-rejections-without-the-usual-words

Three rejections a real inbox gets that don't say "unfortunately" or "regret": "will not be moving forward", "decided not to proceed" and "the position has been filled". All three open with "thank you for applying". Plus one real acknowledgement, so the filter still has something to catch.

**V1.** The doesn't-have words cover all three, so they go to Job search and stay in the inbox. Step 4 reads each thread to its newest message before labelling, which catches the one whose rejection came later. Only the acknowledgement goes to Applications Sent.

**V2.** `except_any` has the same words. Same outcome, and all three are in the inbox after apply.

This case came from giving a stranger only the link: in a made-up inbox, two of four rejections were hidden.
