# Documentation Page

Documentation readers arrive with a task and leave when they finish it. Write
so they find their task, do it once, and trust the result.

**Renders:** Markdown everywhere. Mermaid on GitHub, GitLab, and most docs
sites when enabled. MDX or HTML embeds only where the site supports them.
Check the site config before you use anything beyond Markdown.

## Pick one page type

| Type | Reader need | Shape |
|---|---|---|
| Tutorial | Learn by doing | Goal, prerequisites, numbered steps, result |
| How-to | Finish a task | Task title, prerequisites, strict STE steps, verification |
| Reference | Look up a fact | Tables and lists, consistent order, no narrative |
| Explanation | Understand why | Bottom line first, then reasons; a diagram for structure |

Do not mix types on one page. Link to the other type instead.

## Shape

1. **Title:** the task or the topic in the reader's words ("Rotate the deploy
   key"), not the component name alone.
2. **First paragraph — I:** what the reader gets and when to use this page.
   Prerequisites follow it.
3. **Body — C:** sections that do not overlap, ordered by the reader's task.
4. **Procedures:** strict STE. Numbered, imperative, one action per step,
   condition first, expected result after the step, warnings before it.
5. **Visual:** a Mermaid diagram for architecture, flow, or lifecycle; a table
   for options and settings.

No closing question. End with the verification step, or with links to the next
task.

## Do

- Keep one name per concept across the whole doc set. Add a glossary entry when
  a term is new.
- Show exact commands, paths, and UI labels in the form the reader will see.
- Date-sensitive facts get a version, not "currently" or "recently".

## Don't

- Write the history of the feature in a how-to page.
- Duplicate a reference table in two pages. Link to one.
- Leave a step that says only "configure X". Give the exact action.
