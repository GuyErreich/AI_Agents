# Release & CD setup

Cursor has no artifact registry. This repo’s CD produces a **trustworthy git ref**; marketplaces index that ref.

## Channels

| Channel | Branch / tag | Consumers |
|---|---|---|
| Dev | `dev`, tags `X.Y.Z-dev` | Internal iteration |
| Staging | `staging`, tags `X.Y.Z-rc` | Team marketplace |
| Production | `main`, tags `X.Y.Z` | Public marketplace + team (stable) |

Default branch is **`dev`** (feature / CD entry). Production consumers track **`main`**; staging tracks **`staging`**.

## One-time GitHub setup

### 1. Channel branches

```bash
git push -u origin dev staging main
```

### 2. GitHub App credentials

Install the same GitHub App used by [Action-Semver-Control](https://github.com/GuyErreich/Action-Semver-Control) on this repository (`contents: write`, `pull-requests: write`).

Set repository variable + secret (never commit values):

```bash
gh variable set GH_APP_CLIENT_ID --repo GuyErreich/AI_Agents --body 'Iv1.xxxxxxxx'
gh secret set GH_APP_PRIVATE_KEY --repo GuyErreich/AI_Agents
```

`GH_APP_CLIENT_ID` is the App **Client ID** from the app settings page (not the numeric App ID). Older setups used `secrets.GH_APP_ID`; callers no longer read it.

Verify:

```bash
gh variable list --repo GuyErreich/AI_Agents
gh secret list --repo GuyErreich/AI_Agents
```

**Stateless installation tokens:** GitHub is rolling out longer `ghs_` JWT-format App tokens (~520 characters). This repo treats tokens as opaque strings; no workflow changes are required. After secrets are configured, run the **Validate Stateless App Token** workflow on [Action-Semver-Control](https://github.com/GuyErreich/Action-Semver-Control/actions/workflows/validate-stateless-token.yml) with `enabled` and `disabled`. See [TOKEN_FORMAT.md](https://github.com/GuyErreich/Action-Semver-Control/blob/dev/docs/TOKEN_FORMAT.md) for details.

### 3. Environments

| Environment | Deploy-from policy | Protection |
|---|---|---|
| `staging` | branch `staging` + tags `*.*.*-rc` | No required reviewers |
| `production` | branch `main` + tags `*.*.*` | Required reviewer: `@GuyErreich` |

Re-apply or inspect:

```bash
gh api repos/GuyErreich/AI_Agents/environments
uv run python scripts/bootstrap_github.py --environments-only
```

### 4. Branch rulesets

Two rulesets mirror [PersonalWebsite](https://github.com/GuyErreich/PersonalWebsite) with plugin-specific deviations:

**Standard Flow (dev, staging & main)** — on `dev`, `staging`, `main`:

- Deletion / non-fast-forward blocked
- **Required signed commits** (semver + sync workflows use verified API commits)
- Required checks: `Lint, test, plugin`, `Workflow lint`, `Gitleaks`, `SAST`, `Analyze Python`, `license-check`
- PR: 1 approval, code-owner review, last-push approval, thread resolution
- **Squash merge only** (rebase merges cannot be signed by GitHub)
- Copilot review, code quality, CodeQL scanning, **90% coverage** (via `actions/upload-code-coverage`)

**Linear history (dev only)** — squash-only integration on `dev`; omitted on `staging`/`main` because promotions are merge commits.

**Bypass actors:** repository admins may bypass via pull request only. The Auto Semver Bot GitHub App (`Integration` `2720857`, same as Action-Semver-Control) has **always** bypass so Action Semver Control can finalize dev versions and the promotion workflow can publish verified staging and production commits.

`release/**` is intentionally **not** covered so Action-Semver-Control can force-push release branches.

**Default branch note:** `workflow_dispatch` (e.g. `promote.yml`) registers from the repository default branch (`dev`). Channel tips (`dev` / `staging` / `main`) still own push/tag CD; production publish stays on `main` tags with a manual promote.

Re-apply:

```bash
uv run python scripts/bootstrap_github.py --rulesets-only
```

Dry-run first:

```bash
uv run python scripts/bootstrap_github.py --dry-run
```

### 5. Labels & CODEOWNERS

- `.github/CODEOWNERS` — `@GuyErreich` (required for code-owner review)
- `semver-bump` label — created by `.github/workflows/pr-labeler.yml`

### 6. Cursor marketplace

- **Team marketplace:** import this repo. Cursor's GitHub installer clones **`main`** (it ignores `/tree/…` paths). Enable Auto Refresh (Cursor GitHub App).
- **Public marketplace:** submit once at https://cursor.com/marketplace/publish — every update is manually reviewed. Production publish workflow opens a tracking issue on the first release and attaches a plugin tarball to the GitHub Release.

## Verified commits

| Workflow | Mechanism |
|---|---|
| `auto-semver.yml` / `promote.yml` | Marketplace action `GuyErreich/Action-Semver-Control@v1` + local App token (`signed-commits: true`) |

**Pin:** `GuyErreich/Action-Semver-Control@v1` (floating major tag; currently `1.8.15`). The action input `signed-commits` defaults to false, so callers pass `true`. They mint the token with the local `app-authentication` composite (`vars.GH_APP_CLIENT_ID` + `secrets.GH_APP_PRIVATE_KEY`). Publish workflows use that same composite.

**Concurrency:** `auto-semver.yml` must queue bump runs per target branch (`cancel-in-progress: false`). See [Action-Semver-Control SETUP — Concurrent merges](https://github.com/GuyErreich/Action-Semver-Control/blob/dev/docs/SETUP.md#concurrent-merges--bump-queue) and [TROUBLESHOOTING](https://github.com/GuyErreich/Action-Semver-Control/blob/dev/docs/TROUBLESHOOTING.md).

**Hook file modes:** Keep plugin hooks as `100644` and invoke them with `bash ./hooks/run-python.sh …`. `validate_plugin.py` fails if any file under `plugins/ankyr-review/hooks/` is `100755`. The `@v1` action can rewrite destination modes via a verified Git Database REST fallback when GraphQL `createCommitOnBranch` cannot represent them, so a promote can carry `100644` onto a tip that still has `+x`.

## Version sync

`Action-Semver-Control` updates (via `version_files` in `auto_semver_config.yml`):

- `pyproject.toml`
- `plugins/ankyr/.cursor-plugin/plugin.json`
- `plugins/ankyr-review/.cursor-plugin/plugin.json`
- `plugins/ankyr-git/.cursor-plugin/plugin.json`
- `plugins/ankyr-authoring/.cursor-plugin/plugin.json`
- `plugins/ankyr-python/.cursor-plugin/plugin.json`
- `plugins/ankyr-node/.cursor-plugin/plugin.json`
- `plugins/ankyr-web/.cursor-plugin/plugin.json`
- `plugins/ankyr-designer/.cursor-plugin/plugin.json`
- `plugins/ankyr-writing/.cursor-plugin/plugin.json`
- `plugins/ankyr-cpp/.cursor-plugin/plugin.json`
- `plugins/ankyr-unreal/.cursor-plugin/plugin.json`
- `.cursor-plugin/marketplace.json`

`uv.lock` is **not** in `version_files`. `lock_sync.ecosystems: [uv]` patches the root package version inside the existing lock to PEP 440 (`1.3.1-dev` becomes `1.3.1.dev0`). The action installs a private `uv` for itself and does not use that binary to re-lock the caller repo. Run `uv lock` when dependencies change; a version-only bump does not need a full re-lock.

`scripts/sync_version.py --check` and `validate_plugin.py` remain local/CI guards if manifests ever drift. All 11 plugin manifests share the `pyproject.toml` version. The GitHub Release tarball attaches `plugins/ankyr` (core) only; the marketplace indexes the git ref for every plugin.

## Migration from `ai-agents`

This is a breaking rename. Consumers who installed the old single plugin must:

1. Disable **AI Agents** (`ai-agents`) in Cursor.
2. Enable **Ankyr** (Required) plus the topical plugins they need (`ankyr-review`, `ankyr-git`, `ankyr-authoring`) and language plugins (`ankyr-python`, `ankyr-node`, `ankyr-web`, `ankyr-cpp`, `ankyr-unreal`).
3. Replace local links: `~/.cursor/plugins/local/ai-agents` → `~/.cursor/plugins/local/ankyr` (and the other plugin dirs if used).
4. Skill invocations are now prefixed (`/ankyr-python`, `/ankyr-reviewer`). Project overlays under `.cursor/skills/project/**` are unchanged and still win.

## Local validation

Requires uv, Python 3.12+, and Node.js on `PATH`. Pytest runs `catalog/catalog.js`.

```bash
uv sync --group dev
uv audit --frozen
uv run python scripts/release_gate.py
uv run python scripts/validate_plugin.py
uv run pytest
```

## Coverage baseline

CI uploads Cobertura XML via `actions/upload-code-coverage`. Land coverage on `main` before the ruleset’s `max_coverage_drop` rule can evaluate PRs. Measured surface omits CLI-only scripts (`hook_install_smoke.py`, `release_gate.py`) and thin hook entrypoints not exercised in unit tests.

## Public marketplace checklist

Production tag must be an ancestor of `main` (enforced by `publish-production.yml`). On first production release, a GitHub issue is opened with the submission URL and checklist. Staging publishes are automatic on `*.*.*-rc` tags; production promotion starts through manual dispatch, and GitHub Release publication uses the production environment reviewer.

## Multi-harness download

Staging and production release workflows build the multi-harness archive and
skill index from the tagged Git tree. Each release keeps the core tarball
`ankyr-<tag>.tar.gz` and adds `ankyr-harness-<tag>.tar.gz` with its matching
`ankyr-harness-<tag>-index.json`. The index identifies the source commit,
required plugins, and SHA-256 hashes for each skill's files.

Reproduce the assets locally from a tag and consult the bundled README for
the installation instructions that match that version.

```bash
./ankyr release bundle \
  --ref <tag> --expect-version <tag> --out /tmp/ankyr-release
```

### Prepare and publish

PR CI generates providers from source and uploads a coverage report. The dev
Pages build also regenerates before rendering. Git marketplaces on staging
and production use the provider files committed by promotion.

Action Semver Control still versions and tags dev. Each new dev tag starts
Semver Promotion for staging. Use workflow dispatch from `dev` to promote an
RC tag to `main` or to prepare a dry run. The existing production environment
review gates GitHub Release publication.

1. The read-only job pins the source tag and destination tip, takes the source
   snapshot, and updates its release metadata. It regenerates the provider
   files, validates the destination version, and smoke-tests the archive.
2. The publish job rebuilds the tree from that patch and stops unless the
   resulting hash matches the validated one. It creates a GitHub-signed commit
   with that tree, advances the destination branch, and tags the commit.
3. The tag workflows build release assets from the tagged commit. The bundle
   index points at that commit and its contents match the validated file tree.

Because the release App is a ruleset bypass actor, it updates the protected
branch directly instead of opening a pull request. The prepare job's gate and
the tree-hash check are what authorize the update. Development commits still
use Auto Semver Control's verified commits.

If publishing stops after the branch advances and before tagging, rerun the
failed publish job: it tags the existing branch tip when the tip's tree matches
the artifact. If the branch moved to a different tree, prepare a fresh
candidate.
