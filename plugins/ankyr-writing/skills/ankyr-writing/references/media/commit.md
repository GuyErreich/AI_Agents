# Commit Message

A commit message is read in `git log --oneline`, in blame, and in release notes.
The subject line is the bottom line; the body records why.

**Renders:** plain text. Markdown is shown as literal characters. Lines wrap
badly past 72 columns.

Prefix and split rules belong to `ankyr-ci-commit` and the PR title conventions
in `ankyr-ci-pr` if installed. This file governs the words.

## Shape

1. **Subject:** imperative mood, at most 72 characters (aim for 50), no trailing
   period. Say the effect, not the activity: "fix: keep session after token
   refresh", not "fix: update auth code".
2. **Blank line.**
3. **Body (optional):** why the change exists and what it changes for users or
   callers. One short paragraph, or hyphen bullets grouped by concern (MECE).
   Wrap at 72 columns.
4. **Trailers:** `Refs #123`, `Co-authored-by:` as the project requires.

## Do

- Explain the reason a reviewer could not get from the diff.
- Name the user-visible or caller-visible effect.
- Keep one concern per commit. Two unrelated bullets in the body mean two
  commits.

## Don't

- Use headings, bold, tables, or Mermaid.
- List the files you touched. The diff shows them.
- Write "misc fixes", "WIP", "address review", or "update X".
- Ask a question. Open questions go in the PR.

## Example

```text
fix: keep the session after a token refresh

The refresh handler replaced the session object instead of updating its
token, so open tabs lost their state and logged the user out.

- Update the token in place and keep the session ID.
- Add a regression test for two tabs that refresh at the same time.

Refs #482
```
