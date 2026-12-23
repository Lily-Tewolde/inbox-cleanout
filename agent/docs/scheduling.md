# Scheduling the weekly sweep

Every option below runs `inbox-cleanout sweep`, which is a report unless you add `--apply-auto-approved`. With that flag it changes only categories your config marks `auto_approve: true`, re-checks each thread before changing it, and restores anything active that got swept.

## On your own computer (what I'd pick)

The token stays on your machine.

- **macOS:** copy [`examples/com.example.inbox-cleanout.sweep.plist`](../examples/com.example.inbox-cleanout.sweep.plist), change the paths, put it in `~/Library/LaunchAgents/` and `launchctl load` it. It runs Sundays at 9:17 and writes `sweep-report.md`.
- **Linux or macOS cron:** add the line in [`examples/crontab.txt`](../examples/crontab.txt) with `crontab -e`.

## GitHub Actions

[`examples/github-actions/weekly-sweep.yml`](../examples/github-actions/weekly-sweep.yml) is an example, not a live workflow. It only runs if you copy it into `.github/workflows/` of your own **private** repo with your own `config.yaml`. Before you do, know that the token you store as a secret lets GitHub's runners read and change your mail.

- Scheduled runs are report-only. The report is a run artifact, kept 7 days.
- To apply auto-approved categories, start a run by hand and tick `apply_auto_approved`.
- Secrets it needs: `GMAIL_CREDENTIALS_JSON` and `GMAIL_TOKEN_JSON` (the contents of the two files from [oauth-gmail.md](oauth-gmail.md)).

## In Claude

No script needed: paste [`prompts/weekly-sweep.md`](../prompts/weekly-sweep.md) into a weekly scheduled task with your mail connector on. It follows the same rules, from your `inbox-rules.yaml`.
