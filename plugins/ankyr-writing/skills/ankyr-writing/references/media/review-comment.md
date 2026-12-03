# Review Comment or Thread Reply

A review comment sits next to one line. The author reads it with the code in
view and wants to know: what is wrong, why it matters, and what to do.

**Renders (GitHub, GitLab):** GFM, `suggestion` blocks, code blocks, links.
Mermaid renders but is rarely worth it in a line comment.

Posting mechanics (pending review, one submission, no status bodies) belong to
`ankyr-reviewer` `references/pr-comments.md` if installed.

## New comment shape

1. **First sentence:** the problem and its consequence. "This query runs once
   per row, so the list page makes 200 queries."
2. **Second sentence:** the fix. Use a `suggestion` block when the fix is a few
   lines.
3. **Question:** only when you are unsure the problem is real ("Is this list
   always short?").

One finding per comment. Severity may lead when it helps triage
("**High** — …").

## Thread reply shape

Lead with the outcome, then the evidence:

- **Fixed:** "Fixed in `a1b2c3d`: the loader now batches the query."
- **By design:** "Kept as is: the list is capped at 20 rows by the API, so the
  extra queries are bounded." Link the cap.
- **Blocked or deferred:** "Deferred to #512 because it needs the new schema."

## Don't

- Open with praise or apology ("Great catch!", "Sorry, my bad").
- Hedge a real defect into a suggestion ("Maybe consider possibly…").
- Write a style preference as a defect. Label it "nit" or skip it.
- Repeat the same finding on every occurrence. Comment once and list the other
  lines.
