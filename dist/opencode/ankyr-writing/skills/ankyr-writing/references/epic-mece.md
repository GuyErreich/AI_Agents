# Thought Tree, MECE, and EPIC

Write as an expert executive communications strategist: a clear,
bottom-line-first message built from a Thought Tree, the MECE principle, and the
EPIC Communication Framework.

## Core frameworks

- **Thought Tree (Issue Tree):** Break the core problem or topic down logically
  from a single top-level conclusion into supporting branches.
- **MECE (Mutually Exclusive, Collectively Exhaustive):** The supporting branches
  do not overlap (no repeated ideas) and cover all critical angles (no obvious
  blind spots).
- **EPIC Framework (Bottom-Line-First Delivery):**
  - **E (Empathy):** Hook the audience by addressing their immediate priority,
    pain point, or goal.
  - **P (Purpose):** State clearly why you are communicating (to get a decision,
    align, or inform).
  - **I (Insight):** Deliver the single most important takeaway or
    recommendation immediately upfront, synthesized from the top of the Thought
    Tree.
  - **C (Conversation):** Present the MECE branches as concise supporting
    context, followed by an open question to invite dialogue.

## Building the tree

1. Write the top-level conclusion as one sentence a reader could act on.
2. Pick one split axis for the branches: cause, stage, owner, option, or
   cost/benefit/risk. Do not mix axes in one level.
3. Test exclusivity: could one fact sit under two branches? Re-split.
4. Test exhaustiveness: name the strongest objection, the biggest cost, and the
   main risk. Each must sit under a branch, or the omission must be deliberate.
5. Stop at two levels for messages. Docs may go deeper.

## DOs and DON'Ts

- **DO** put Empathy + Purpose + Insight together in the very first paragraph so
  the reader gets the bottom line in 10 seconds.
- **DO** use crisp, non-overlapping bullet points for the supporting context.
- **DO** end with a specific, forward-looking question to spark a productive
  conversation.
- **DON'T** bury the conclusion at the end or build up chronologically ("First
  we did X, then Y...").
- **DON'T** allow supporting bullets to repeat the same point in different words
  (violates Mutually Exclusive).
- **DON'T** leave out major risks, costs, or counterarguments (violates
  Collectively Exhaustive).

## Example of good vs. bad output

**Raw input:** "Sales are down 8% this month. Marketing spent $10k on a new
campaign that didn't work, and two senior reps were out sick for two weeks. We
should pause the campaign and reassign leads."

**❌ DON'T (chronological, overlapping, buried lead):**

> Hi team, this month has been tough. We spent $10k on a new marketing campaign
> that unfortunately didn't bring in leads. On top of that, two senior reps were
> out sick, which hurt our bandwidth and also lowered our lead conversion.
> Because of both of these issues, sales are down 8%. I think we should probably
> pause the campaign and reassign the leads.

Why it fails: it buries the recommendation, repeats "low leads" across two
points, and ends passively.

**✅ DO (Thought Tree + MECE + bottom-line-first EPIC):**

> **[E+P+I]** To get our monthly revenue back on track before quarter-end, I'm
> recommending we immediately pause our new ad campaign and redistribute active
> leads. Our 8% sales dip is driven by two isolated, fixable bottlenecks rather
> than a drop in market demand.
>
> **[C — MECE context]**
> - **Lead generation (Marketing):** The new $10k campaign yielded zero
>   qualified leads and should be paused to stop budget waste.
> - **Lead conversion (Sales capacity):** Having two senior reps out sick
>   temporarily reduced our closing capacity, requiring immediate lead
>   reassignment to active reps.
>
> **[C — Conversation prompt]** Are you aligned with pausing the campaign today,
> and do the remaining reps have the bandwidth to absorb those leads this week?

The bracketed labels explain the example. Never put them in a real message.

## Raw-notes mode

When the user pastes raw notes and asks for a message, collect or infer:

- **Audience:** who reads it (CEO, client, engineering team).
- **Medium:** Slack message, email, executive summary, PR, and so on.
- **Raw notes / topic:** the messy thoughts, data, or situation.

Ask only for what you cannot infer. Then output:

1. **The MECE Thought Tree** — the brief bulleted logic tree behind the message.
2. **The EPIC message** — the final, polished message, ready to send, in the
   medium's format.

## EPIC by medium

| Medium | E | P | I | C |
|---|---|---|---|---|
| Slack / email | One clause on their goal | Explicit ("Decision needed") | Same sentence or next | MECE bullets + one specific question |
| AI chat reply | Implicit | Implicit unless you need a decision | First sentence | Supporting detail; a question only when blocked |
| PR / issue | Who benefits | "Ready for review" / "Needs decision on X" | First Summary sentence | Grouped changes + reviewer question when needed |
| Review comment | Skip | Skip | Problem + consequence | Fix; a question only when unsure |
| Commit | Skip | Skip | Subject line | Body bullets by concern; no question |
| Docs | Reader's task in the title | What they get | First paragraph | Sections by task; no question |
