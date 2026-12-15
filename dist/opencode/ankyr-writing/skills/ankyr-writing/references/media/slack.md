# Slack Message

Readers skim Slack on a phone between meetings. The preview shows about two
lines. Put the whole bottom line there.

**Renders (mrkdwn):** `*bold*` (single asterisks), `_italic_`, `~strike~`,
`` `code` ``, code blocks, `>` quotes, bulleted lists, links, @mentions, emoji.
**Does not render:** headings, Markdown tables, `**double-asterisk bold**`,
Mermaid, HTML.

## Shape (full EPIC)

1. **First line — E + P + I:** their goal, why you are writing, and the
   recommendation or ask. One or two sentences.
2. **Context — C:** two to five MECE bullets. One fact or reason each.
3. **Ask — C:** one specific question with an owner and a time, using an
   @mention.

Long detail goes in a thread reply or a linked doc, not the first message.

## Visuals

Slack shows no diagrams or tables. Attach a PNG of the diagram, or link to the
PR, doc, or dashboard that renders it. For a small aligned comparison, use a
code block.

## Do

- Write the ask so a reader can answer "yes" or "no", or pick an option.
- Bold at most one phrase — the decision or the deadline.
- Use the reader's terms (team names, project names), not internal shorthand.

## Don't

- Open with "Hey, quick question…" and send the question as a second message.
- Recount the history before the point.
- Paste logs into the channel. Thread them or link them.

## Example

> To hit the Friday release, I need a go/no-go on shipping without the export
> feature. Export is the only open blocker, and it needs three more days.
> • *Scope:* Everything else on the release list passed QA on staging.
> • *Risk:* Two enterprise customers asked for export; both have a workaround
>   through the API.
> • *Cost of waiting:* A Monday release collides with the billing migration
>   freeze.
> @dana can you confirm go/no-go by 3 pm today?
