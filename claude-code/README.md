# Claude Code version

The method as I ran it: Claude does the work through your Gmail or Outlook connector, and once you approve the filters and rules, it adds them for you in Chrome, or tells you exactly what to add. No code, no setup beyond turning a connector on.

## Start here

1. Turn on the Gmail or Outlook connector in Claude.
2. Paste the prompt from [`prompts/cleanout.md`](prompts/cleanout.md).
3. Read the dry run report and say go.
4. Optional: connect [Claude in Chrome](https://claude.com/chrome) and stay signed in to your mail there, so Claude can add the filters for you.

Or install it as a skill (see the main [README](../README.md#install)) and say _clean out my inbox_.

## What's here

| File | What it is |
|---|---|
| [`skills/inbox-cleanout/SKILL.md`](skills/inbox-cleanout/SKILL.md) | The steps and the safety rules Claude follows |
| [`prompts/cleanout.md`](prompts/cleanout.md) | The prompt to paste |

## What it does and doesn't do

- It labels, archives and trashes through the connector, after the dry run and your go.
- The connectors can't create Gmail filters or Outlook rules. Claude shows you each one first, then adds the ones you approve through Claude in Chrome. Without Chrome, it writes out the exact settings and you add them.
- It never sets up forwarding or auto-replies, and never changes filters you already have.
- It's a one-time cleanout. For a weekly sweep, new-category discovery, an unsubscribe list and a script that runs without Claude, use the [agent version](../agent/).
