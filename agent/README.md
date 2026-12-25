# Agent version

The upgraded version: the same method with a config of categories, a dry run every time, safety rails that can't be switched off, an unsubscribe list, discovery of new categories, and a weekly sweep. It comes two ways:

- **As a skill** for Claude with your mail connector: [`skills/inbox-agent/SKILL.md`](skills/inbox-agent/SKILL.md), with prompts in [`prompts/`](prompts/).
- **As a Python script**, `inbox-cleanout`, that runs on its own against the Gmail API or Microsoft Graph, from cron, launchd or GitHub Actions.

## Quickstart (script)

```bash
git clone https://github.com/Lily-Tewolde/inbox-cleanout && cd inbox-cleanout
pip install "./agent[gmail]"            # or [outlook], or both: [gmail,outlook]
cp agent/config.example.yaml config.yaml # then put your own addresses and senders in it

# try it on the made-up sample mailbox first, no account needed
inbox-cleanout plan --config agent/config.example.yaml --provider fake --fixture agent/examples/sample-mailbox.json

# then your real mailbox (OAuth setup: docs/oauth-gmail.md or docs/oauth-outlook.md)
inbox-cleanout plan --config config.yaml --provider gmail --out plan.json   # dry run, changes nothing
inbox-cleanout apply --plan plan.json --confirm --config config.yaml --provider gmail
```

`apply` shows the plan again and waits for you to type `apply`. Without `--confirm` it refuses.

## Commands

| Command | What it does | Changes mail? |
|---|---|---|
| `plan` | The dry run: counts per category, samples, what's protected and why. `--out` saves it for `apply`. | No |
| `apply --plan plan.json --confirm` | Applies a reviewed plan. Re-reads each thread first and skips any that changed, then restores anything active that got swept. | Yes, after you type `apply` |
| `unsubscribe-list` | Senders with their `List-Unsubscribe` links, for you to click | No |
| `discover` | Groups the senders no category caught and proposes categories, with the YAML to paste | No |
| `rules` | Gmail filters (instructions plus an import file) and Outlook rules plus a blocked-senders list | No. You add them, or Claude does in Chrome once you approve |
| `sweep` | The weekly report: plan, proposals, unsubscribe links. `--apply-auto-approved` applies only categories marked `auto_approve: true` | Only with that flag |

## Example dry run

This is the real output for the sample mailbox in [`examples/`](examples/) (a test checks it stays current):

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

By category (what would change)
  Ads: 3 thread(s), move to Trash
    - [ad1] "Our biggest sale ends tonight" from hello@deals.shop.example
    - [ad2] "New arrivals just for you" from news@news.brand.example
    - [u1] "Weekend sale" from hello@deals.shop.example
  Applications Sent: 2 thread(s), label + archive
    - [ack1] "Thank you for applying to Northwind" from careers@northwind.example
    - [ack2] "Application received: Operations Lead" from no-reply@jobs.fabrikam.example
  Bounces: 1 thread(s), move to Trash
    - [lonebounce] "Delivery Status Notification (Delay)" from mailer-daemon@googlemail.example
  Clients: 1 thread(s), label (stays in inbox)
    - [active] "Kickoff notes" from priya@client.example
  DMARC reports: 2 thread(s), move to Trash
    - [dmarc1] "Report domain: example.org Submitter: mail.example Report-ID: 123" from noreply-dmarc-support@mail.example
    - [dmarc2] "DMARC aggregate report for example.org" from dmarcreport@reports.example
  Dev notifications: 2 thread(s), label + archive
    - [gh] "[acme/app] Run failed: tests - main" from notifications@github.com
    - [cf] "Your domain's certificate renews soon" from noreply@notify.cloudflare.com
  Job search: 2 thread(s), label (stays in inbox)
    - [rej1] "Thank you for applying to Contoso" from talent@contoso.example
    - [rej2] "Thank you for applying" from no-reply@jobs.fabrikam.example
  Newsletters: 1 thread(s), label + archive
    - [u2] "This week in gardening: issue #12" from digest@letters.example
  Old mail (archive): 2 thread(s), archive (old)
    - [stale] "Your spring event details" from events@venue.example
    - [revived] "Catching up" from hello@oldjob.example
  Package lockers: 1 thread(s), move to Trash
    - [locker] "Your parcel is ready for pickup at Main St" from notify@lockers.example
  Promotions: 2 thread(s), label + archive
    - [promo1] "25% off kettles this weekend" from hi@kettle.example
    - [fdpromo] "40% off your next order" from orders@fooddelivery.example
  Receipts & bills: 1 thread(s), label (stays in inbox)
    - [rcpt] "Your order receipt from Noodle Bar" from orders@fooddelivery.example

Protected (never touched)
  - [sent] "Following up on the Product role": you wrote in this thread
  - [starad] "Gift card inside": starred
  - [family] "Family plan offer": your label: Family
  - [keepold] "Lease documents": keep label: Keep
  - [stardmarc] "Report domain: example.org Submitter: mail.example": starred
  - [u4] "Club update": you wrote in this thread

Notes
  - [rej2] "Thank you for applying": kept: old thread with a recent reply (active in the last 14 days)
  - [active] "Kickoff notes": kept: old thread with a recent reply (active in the last 14 days)
```

## Config

Everything is in [`config.example.yaml`](config.example.yaml), with comments: your addresses, what's protected, the archive age (90 days, by a thread's newest message), shared senders, and the categories in priority order. Actions are `label`, `skip_inbox`, `trash` and `none`. There is no delete, and the config refuses one.

## Setup and scheduling

- [docs/oauth-gmail.md](docs/oauth-gmail.md): your own Google OAuth client, scope `gmail.modify` (can't permanently delete).
- [docs/oauth-outlook.md](docs/oauth-outlook.md): your own app registration, `Mail.ReadWrite` only (can't send).
- [docs/scheduling.md](docs/scheduling.md): launchd, cron, the example GitHub Actions workflow, or a Claude scheduled task.

## Tests

```bash
pip install -e "./agent[dev]"
pytest agent/tests
python evals/run_evals.py
```
