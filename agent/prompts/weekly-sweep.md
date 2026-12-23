# Weekly sweep prompt

Paste this into a scheduled task in Claude (weekly, at a time you'll be around to read it). Each run starts fresh, so the prompt carries everything it needs. Change the parts in brackets first.

```text
Run my weekly inbox sweep on [Gmail / Outlook]. Follow step 7 of https://github.com/Lily-Tewolde/inbox-cleanout/blob/main/agent/skills/inbox-agent/SKILL.md and its safety rails, with my rules from inbox-rules.yaml in [my inbox folder]. Read that file first; it outranks anything else. Only apply categories it marks auto_approve: true, re-checking each thread right before you change it, and take the snapshot and restore anything active that got swept. Never send anything, never open or submit an unsubscribe link, never permanently delete. Everything else goes in the report as a proposal: new categories with their YAML, new filters or rules to add, and new unsubscribe links for me to click. Save the report to sweep-reports/<today's date>.md in that folder and end with two lines: what changed on its own, and what's waiting for my yes. If anything is unclear, change nothing and say so in the report.
```

Tips:

- Leave every category's `auto_approve` off for the first few weeks and just read the reports.
- Good first ones to turn on: Dev notifications and Newsletters. Leave anything that trashes off until you've watched it for a while.
