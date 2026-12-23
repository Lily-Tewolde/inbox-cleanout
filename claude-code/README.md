# Claude Code version

The method as I ran it: Claude does the work through your Gmail or Outlook connector, and you add the filters and rules in the web settings when it tells you to. No code, no setup beyond turning a connector on.

## Start here

1. Turn on the Gmail or Outlook connector in Claude.
2. Paste the prompt from [`prompts/cleanout.md`](prompts/cleanout.md).
3. Read the dry run report and say go.

Or install it as a skill (see the main [README](../README.md#install)) and say _clean out my inbox_.

## What's here

| File | What it is |
|---|---|
| [`skills/inbox-cleanout/SKILL.md`](skills/inbox-cleanout/SKILL.md) | The steps and the safety rules Claude follows |
| [`prompts/cleanout.md`](prompts/cleanout.md) | The prompt to paste |

## What it does and doesn't do

- It labels, archives and trashes through the connector, after the dry run and your go.
- It can't create Gmail filters or Outlook rules. It writes each one out with the exact settings path and you add it.
- It's a one-time cleanout. For a weekly sweep, new-category discovery, an unsubscribe list and a script that runs without Claude, use the [agent version](../agent/).
