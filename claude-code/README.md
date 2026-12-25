# Simple version

It works in the Claude app, Cowork and Claude Code. You don't need to code, even though the folder is called `claude-code`.

The method as I ran it: Claude does the work through your Gmail or Outlook connector, and once you approve the filters and rules, it adds them for you in Chrome, or tells you exactly what to add. No code, no setup beyond turning a connector on.

## Start here

1. [Turn on your email](#turn-on-your-email) in Claude.
2. Optional: connect [Claude in Chrome](https://claude.com/chrome) and stay signed in to your mail there, so Claude can add your filters for you at the end.
3. Paste the prompt from [`prompts/cleanout.md`](prompts/cleanout.md).
4. Read the dry run report and say go. A dry run is a practice round: Claude shows you what it would move, and nothing changes yet.

If Claude says it can't open the link in the prompt, open [the steps](skills/inbox-cleanout/SKILL.md), copy the whole page and paste it in instead.

Or install it as a skill (see the main [README](../README.md#install)) and say _clean out my inbox_.

## Turn on your email

1. Go to [claude.ai/customize/connectors](https://claude.ai/customize/connectors).
2. Find **Gmail**, or **Microsoft 365** for Outlook, and click Connect. For Outlook, choose Personal account or Work or school account.
3. In your chat, click **+**, then **Connectors**, and switch it on.
4. Use **Manual** mode, or set the connector's tools to **Always ask** where you see that option. Then Claude has to ask before each change, on top of waiting for your go.

Personal Outlook, Hotmail and Live accounts work on Free, Pro, Max and Ultra. On a Team or Enterprise plan, or with a work account, an admin may need to turn it on first.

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
