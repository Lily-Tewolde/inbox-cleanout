# Cleanout prompt (agent version)

Paste this into Claude with your Gmail or Outlook connector on, and a folder connected where Claude can keep your rules file. Change the parts in brackets first.

```text
Sort my [Gmail / Outlook] inbox properly. I send from [you@example.com] and my keep label is [Keep]. Follow https://github.com/Lily-Tewolde/inbox-cleanout/blob/main/agent/skills/inbox-agent/SKILL.md and keep its safety rails on the whole time. Keep my rules in inbox-rules.yaml in this folder, starting from the example config in that repo, and swap the example senders for the ones in my mail. Show me the dry run report first, with the categories you'd add, my unsubscribe list and the filters or rules I should set up, then wait for my go. Don't mark any category auto-approved yet.
```
