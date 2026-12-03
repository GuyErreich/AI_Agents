# PR or Issue Description

Reviewers decide in the first screen whether to review now, what to look at
first, and what to ask. Write for that screen.

**Renders (GitHub, GitLab):** GFM, tables, fenced Mermaid, `<details>`, task
lists, images and GIFs by upload, issue and commit links.

Title prefixes, the Summary + Test plan template, and section names belong to
the project or the active PR and issue workflow. This file governs the words
inside them.

## PR shape

1. **First Summary sentence — I:** what changes, for whom, and why, in one
   sentence. Add the purpose when you need something: "Needs a decision on the
   retry limit before merge."
2. **Grouped changes — C:** bullets under the template's sections. One change
   per bullet, effect first. No two bullets describe the same change.
3. **Visual:** add a Mermaid diagram when the PR changes a flow, a state
   machine, a data model, or the architecture. Show before and after when the
   change is structural. Add a screenshot or GIF for any UI change.
4. **Risks:** name the rollout, migration, or compatibility risk, or state that
   there is none. A reviewer must not discover it.
5. **Test plan:** strict STE steps. Imperative, one action each, expected
   result stated.
6. **Reviewer question:** a specific question when you need a decision or a
   focused look ("Is 3 retries enough for the webhook path?").

Put long logs, full output, and secondary detail in `<details>`.

## Issue shape

- **Bug:** a one-sentence impact statement first. Then expected behavior,
  actual behavior, and reproduction steps (strict STE, numbered, with versions).
- **Feature or task:** the problem and who has it, then the proposal, then the
  open question or decision needed.

## Don't

- Retell the commit history ("First I tried X, then reverted…").
- Paste a diff summary that only lists files.
- Leave template placeholders or empty sections.

## Example (PR Summary)

> Webhook deliveries now retry with backoff, so a short outage at the receiver
> no longer drops events. Needs a decision on the retry ceiling.
>
> ```mermaid
> sequenceDiagram
>   Dispatcher->>Receiver: POST event
>   Receiver-->>Dispatcher: 503
>   Dispatcher->>Queue: requeue with backoff (1s, 4s, 16s)
>   Queue->>Dispatcher: redeliver
>   Dispatcher->>Receiver: POST event
>   Receiver-->>Dispatcher: 200
> ```
>
> **Risk:** retries can deliver an event twice. Receivers already deduplicate
> on `event_id`.
>
> Is a ceiling of three retries right for enterprise receivers, or do we need
> five?
