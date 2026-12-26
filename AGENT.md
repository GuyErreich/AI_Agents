# Workspace Agent Notes

This repository is the Ankyr Cursor plugin family (`ankyr`, `ankyr-review`, `ankyr-git`, `ankyr-authoring`, `ankyr-python`, `ankyr-node`, `ankyr-web`, `ankyr-designer`, `ankyr-character`, `ankyr-writing`, `ankyr-cpp`, `ankyr-unreal`, `ankyr-animation`). Consuming apps keep only a project overlay (`.cursor/skills/project/**`, `.cursor/rules/project/**`, `AGENT.md`).

## Validate

- Base branch for branch/PR diffs: `dev` (feature work). Production consumers track `main`; staging tracks `staging`.
- Toolchain: GitHub CLI 2.90.0+ and Git 2.20+ are required for stacked PRs (`gh stack`). CI and milestone skills read this requirement. Upgrade `gh` before running `ankyr-ci-pr-clearance`; do not work around an old CLI with REST calls.
- On `dev` and its feature branches, run `./ankyr build --check-source` and then `./ankyr build --prune` before validation. Commit canonical inputs. Promotion commits the generated outputs on `staging` and `main`.
- Plugin manifests: `uv run python scripts/validate_plugin.py` — must succeed (includes the generated-tree drift check).
- Harness parity: `uv run python scripts/build_harness.py --check` — Cursor manifests/hooks, Claude manifests/marketplace/agents/hooks, Claude rule copies, Codex manifests/marketplace/hooks/agents/skill metadata, and OpenCode packages under `dist/opencode/` must match the neutral tree; regenerate with `uv run python scripts/build_harness.py`.
- Version sync: `uv run python scripts/sync_version.py --check` — must succeed (generated manifests match `pyproject.toml`).
- Lint: `uv run ruff check plugins/ankyr-review/hooks scripts` — 0 errors required.
- Format: `uv run ruff format --check plugins/ankyr-review/hooks scripts` — must succeed.
- Types: `uv run ty check --extra-search-path plugins/ankyr-review/hooks --extra-search-path scripts` — must succeed (Astral ty; CLI extra paths required so PEP 723 entrypoints resolve sibling imports).
- Tests: `uv run pytest` — must succeed (tests live under repo `tests/`, not inside the shipped plugin). Node.js must be on `PATH`; the catalog filter test runs `catalog/catalog.js`.
- Dependency audit: `uv audit --frozen` — must succeed; remediate with `uv audit --upgrade` when appropriate, then re-check.
- Release gate (local): `uv run python scripts/release_gate.py` — must succeed before tagging / promote.
- Secrets: Gitleaks in CI (`secret-scan.yml`); locally `pre-commit run gitleaks --all-files`.

CI and milestone skills read these commands and the base branch from this block.

- Run the full Validate suite (plugin, lint, format, types, tests, dependency audit) at review / commit / PR milestones.
- Run the release gate at the release milestone (before promote to `main` / production tag).
- Record pass/fail from raw shell exit codes.

## Worktrees

- Base branch for new worktrees: `dev` (same as Validate).
- This repo has no `.wtp.yml`. Prefer `wtp` when configured elsewhere; otherwise use the `git worktree` fallback in `skills/ankyr-ci-worktree/SKILL.md` (e.g. under `~/Development/worktrees/AI_Agents/<prefix>/<slug>`).
- Project-specific `base_dir` and post-create hooks belong in consuming-repo `AGENT.md` / `.wtp.yml`, not here.

## Review scope

When reviewing, materialize the full surface: the tier diff (for PR/push prefer `merge-base...HEAD` against `dev` for feature work, or against `main` for production release PRs), plus this `AGENT.md`, plus the skills routed by the changed file types.
