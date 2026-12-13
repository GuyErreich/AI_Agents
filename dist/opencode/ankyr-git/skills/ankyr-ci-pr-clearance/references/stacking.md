# Stacking Execution, Backup Refs, and `gh stack`

Execute a split only after the user explicitly approves the layer plan **and** authorizes **commit** and **push**.

`gh stack` exists only on GitHub CLI 2.90.0+ and Git 2.20+. Check what the local `gh` supports with `gh --version` (and `gh stack --help` before running) instead of assuming it.

- If `gh stack` is present, use it. If it isn't, fall back (see "Fallback when `gh stack` is missing" below): push each layer branch, open chained draft PRs with `gh pr create --draft --base <parent>`, and link them later with `gh stack link` once the CLI supports it.
- If the consuming repo's `AGENT.md` declares a minimum `gh` version, that minimum rules. Never tell a user their `gh` "must" be upgraded; report what the current `gh` supports and fall back to what works.
- `gh pr edit` failing with `repository.pullRequest.projectCards` means an old `gh` (Projects classic sunset). The fix is a different `gh`, not a REST workaround.

## 1. Save a backup ref first

Before creating layer branches or resetting/checking out files, capture the full current branch state (including any uncommitted changes) in an isolated git ref outside `refs/heads/` and `refs/stash`:

```bash
CUR_BRANCH="$(git branch --show-current)"
BACKUP_SHA="$(git stash create "pr-clearance-backup-${CUR_BRANCH}")"
if [ -z "$BACKUP_SHA" ]; then
  BACKUP_SHA="$(git rev-parse HEAD)"
fi
git update-ref "refs/backups/pr-clearance/${CUR_BRANCH}" "$BACKUP_SHA"
echo "Backup saved at refs/backups/pr-clearance/${CUR_BRANCH} -> ${BACKUP_SHA}"
```

Recovery if anything goes wrong:

```bash
git checkout -B "${CUR_BRANCH}-recovery" "refs/backups/pr-clearance/${CUR_BRANCH}"
```

## 2. Worktree behavior

- Work inside the linked worktree for the feature branch (never the primary checkout or `<base>`).
- `git worktree` refuses to check out a branch that is already checked out in another worktree; inspect `git worktree list` before switching or creating branches.
- Layer branches can be created sequentially in the current worktree (`git switch -c <layer-branch> <parent>`) once the backup ref is saved, or in dedicated worktrees if parallel validation is needed.

## 3. Slice and stage selectively

For each layer in dependency order (layer 1 based on `git merge-base HEAD <base>` or `<base>`; layer `k` based on layer `k-1`):

1. Create the layer branch from its parent:

```bash
git switch -c <layer-branch> <parent-branch-or-base>
```

2. Materialize only this layer's changes from the backup ref:
   - Whole files added/modified in this layer: `git checkout "refs/backups/pr-clearance/${CUR_BRANCH}" -- <path1> <path2>`
   - Files deleted in this layer: `git rm -- <deleted-path>`
   - Hunk-level splits inside one file: apply only the layer's patch hunks (for example via a scoped diff/patch file with `git apply --cached` or editing the file to match the layer's hunks) and verify `git diff --cached` contains only that layer's hunks.
   - Stage **only named files or hunks** (`git add -- <explicit-paths>`). Never use `git add -A`, `git add .`, or interactive `git add -i`.
3. Run the repository's `AGENT.md` **Validate** commands on this layer before committing so every layer builds and passes tests standalone.
4. Commit with a Conventional Commit message (`feat:`, `fix:`, `refactor:`, etc.).

## 4. `gh stack` submission (drafts)

Check `gh stack --help` before running to confirm installed flags.

Standard flow:

```bash
gh stack init --base <base>
# For each layer branch in dependency order:
gh stack add <layer-branch>
# Submit the stack as draft PRs:
gh stack submit --draft
```

(If `gh stack init` accepts the branch list directly in the installed version, `gh stack init --base <base> <b1> <b2> ...` followed by `gh stack submit --draft` registers the chain in one step.)

## 5. Fallback when `gh stack` is missing

If `gh stack` is not installed (`gh extension list` lacks it):

1. Push each layer branch in order (only under explicit commit + push consent):

```bash
git push -u origin <b1>
git push -u origin <b2>
```

2. Create each PR as a **draft** pointing at its parent branch:

```bash
gh pr create --draft --base <base> --head <b1> --title "<type>: <layer 1 summary>" --body "<body with stack table>" --assignee @me
gh pr create --draft --base <b1> --head <b2> --title "<type>: <layer 2 summary>" --body "<body with stack table>" --assignee @me
```

3. Once `gh stack` is available (or in an environment that has it), link the existing chain:

```bash
gh stack link
```
