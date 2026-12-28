# Ankyr

Portable agent plugins: the same skills, rules, subagents, and review-loop hooks for Cursor, Claude Code, Codex, and other harnesses. Project-specific overlay (Supabase, deploy secrets, `AGENT.md`) stays in each application repo.

Ankyr (from Greek *ankyra*, anchor, and *Ananke*, necessity) is the default when a project is silent. The project's `AGENT.md` chain, rules, and skills always win.

> **Multi-harness status:** All four installs below — Cursor, Claude Code, Codex, and OpenCode — plus the skills-only installer are supported, generated from one canonical plugin tree.

Browse every plugin and what it supplies in the [plugin catalog](https://guyerreich.github.io/AI_Agents/). The page shows one card per plugin with search and a kind filter, and opens details in a panel. The page layout lives in `catalog/`; `scripts/build_catalog.py` fills only the per-plugin lists and writes `site/`. The catalog ships in three channels on the one Pages site: production at the root (from `main`), plus [staging](https://guyerreich.github.io/AI_Agents/staging/) and [dev](https://guyerreich.github.io/AI_Agents/dev/) in subfolders. Staging and production refresh when their release workflows succeed (`.github/workflows/pages.yml`); dev refreshes on every push to `dev`. One-time setup: **Settings → Pages → Source: GitHub Actions**.

Plugins:

- [`plugins/ankyr`](plugins/ankyr) — core (engineering, hierarchy, quality, always-on floor rules)
- [`plugins/ankyr-review`](plugins/ankyr-review) — reviewer, PR resolver, improve-code, review loops, subagents, hooks
- [`plugins/ankyr-git`](plugins/ankyr-git) — worktree, commit, issue, PR, PR clearance (+ `pr-splitter` agent), push, release
- [`plugins/ankyr-authoring`](plugins/ankyr-authoring) — agent-hierarchy, improvement-protocol
- [`plugins/ankyr-python`](plugins/ankyr-python) — Python
- [`plugins/ankyr-node`](plugins/ankyr-node) — TypeScript / JavaScript
- [`plugins/ankyr-web`](plugins/ankyr-web) — UI, UX, React, Three.js
- [`plugins/ankyr-designer`](plugins/ankyr-designer) — UI/UX design planning (approach, reasons, wireframes)
- [`plugins/ankyr-character`](plugins/ankyr-character) — stylized 3D character studies, sculpting and review ([illustrated fieldbook](plugins/ankyr-character/skills/ankyr-character-sculpt/assets/character-form-fieldbook.pdf))
- [`plugins/ankyr-writing`](plugins/ankyr-writing) — bottom-line-first writing (EPIC, MECE, ASD-STE100, medium-aware visuals)
- [`plugins/ankyr-cpp`](plugins/ankyr-cpp) — C++20
- [`plugins/ankyr-unreal`](plugins/ankyr-unreal) — Unreal Engine 5
- [`plugins/ankyr-animation`](plugins/ankyr-animation) — character motion, six reviewers and Blender contact checks

### Character modeling

Choose one character skill for the current pass. The [fieldbook](plugins/ankyr-character/skills/ankyr-character-sculpt/assets/character-form-fieldbook.pdf) includes anatomy diagrams, worked examples and twelve failure diagnoses.

- `ankyr-character-study` compares references and estimates depth from registered orthographic landmarks.
- [`ankyr-character-research`](plugins/ankyr-character/skills/ankyr-character-research/SKILL.md) retrieves tested lessons, investigates unresolved questions and checks garment layers against a silhouette. Includes a local library, a synthetic example and a [four-role workflow](plugins/ankyr-character/skills/ankyr-character-research/references/team.md).
- `ankyr-character-sculpt` guides shape, attachment and clothing work in Blender.
- `ankyr-character-review` checks visual evidence and includes a background mesh report.

Use the reference, anatomy or mesh reviewer for an independent critique on request. The plugin provides guidance and local diagnostics. Live editing needs a separate Blender connection.

The research workflow adapts [Matt Pocock’s research skill](https://github.com/mattpocock/skills/blob/main/skills/engineering/research/SKILL.md). Its [MIT notice](plugins/ankyr-character/skills/ankyr-character-research/LICENSE-Matt-Pocock.txt) travels with the skill.

## Install skills in any agent

Run `./ankyr --help` from the checkout or an extracted release bundle. The
launcher uses Bash and [uv](https://docs.astral.sh/uv/). You can also invoke it
by absolute path from a consumer project. If you add its directory to your
`PATH`, use `ankyr` from anywhere.

The skills-only installer copies whole skill directories (`SKILL.md` plus `references/`, `assets/`, and `scripts/`) into native discovery folders and records what it owns. Use repeatable `--target` flags to share a folder where agents can read the same copy. The installer reports the folders and their readers and checks for unowned skills at the destinations before writing.

| Agent | User scope | Project scope |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Cursor | `~/.cursor/skills/` | `.cursor/skills/` |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |

```bash
# One skill for Claude Code, user scope
./ankyr install skill ankyr-react --target claude

# One project selection for all four agents
./ankyr install skill ankyr-react --scope project --project /path/to/project \
  --target claude --target codex --target cursor --target opencode --dry-run

# Preview, verify, update, remove, restore
./ankyr install skill --plugin ankyr-git --dry-run
./ankyr install skill --check
./ankyr install skill --update
./ankyr install skill --remove
./ankyr install skill --restore
```

The installer writes `.ankyr-install.json` in the destination with the release version, selected plugins, and each skill's source. `--check` compares the recorded selection to this checkout, `--update` refreshes those same skill IDs from this checkout, and `--restore` reinstates the most recent backup. `--remove` deletes installer-owned skills. Supply the same target and scope flags for each operation.

The four-agent example uses `.claude/skills/` for Claude Code and `.agents/skills/` for Codex and Cursor. OpenCode reads both and resolves one entry per ID. Pass the same command without `--dry-run` to install. If a selected agent can already discover a copy in another standard skill folder, the installer reports that path and stops. Use the doctor to check the sources that Codex and OpenCode actually load, including native plugin entries.

When OpenCode is an explicit target, the installer rejects selections that include the PR review loop. Select specific supported skills for that target. Installing the native OpenCode review package makes local review and the other supported review skills available.

Claude rules are separate because Claude plugins cannot ship rules: `scripts/install_rules.py` copies the generated `dist/claude/rules/` files into `.claude/rules/` or `~/.claude/rules/` with the same check, remove, and restore behavior.

### Check a consumer install

Run the doctor from the Ankyr checkout and point it at the consumer project. Select the installed skill IDs or plugins.

```bash
./ankyr doctor --provider codex --skill ankyr-react --project /path/to/project
./ankyr doctor --provider opencode --plugin ankyr-web --project /path/to/project
```

The doctor compares runtime-discovered skills with this checkout and lists their source paths. It reports native skill discovery for Codex and OpenCode. Live T3 behavior has a separate verification step.

### Install from a release

Choose a tag on [GitHub Releases](https://github.com/GuyErreich/AI_Agents/releases)
and download its `ankyr-harness-<tag>.tar.gz` and matching skill index when
available. Extract the archive and run the installer from that directory. Its
README, skills, provider packages, and companion files come from the same tag.

### Copyable setup prompt

```text
Set up Ankyr for me from https://github.com/GuyErreich/AI_Agents/releases/latest.
Ask me for any missing choices about skills or plugins, target agents, and project or user scope.
Download and extract ankyr-harness-<tag>.tar.gz for that release. If the asset is unavailable, use the tagged source archive and its README. For individual skills, preview and run ./ankyr install skill with the selected targets. For full plugins, follow each target's native installation steps and include required dependencies and companion files. Check the effective skill sources and report any duplicates or unavailable capabilities.
```

## Install in Cursor

### Local (this machine)

```bash
mkdir -p ~/.cursor/plugins/local
ln -sfn "$(pwd)/plugins/ankyr" ~/.cursor/plugins/local/ankyr
ln -sfn "$(pwd)/plugins/ankyr-review" ~/.cursor/plugins/local/ankyr-review
ln -sfn "$(pwd)/plugins/ankyr-git" ~/.cursor/plugins/local/ankyr-git
ln -sfn "$(pwd)/plugins/ankyr-authoring" ~/.cursor/plugins/local/ankyr-authoring
ln -sfn "$(pwd)/plugins/ankyr-python" ~/.cursor/plugins/local/ankyr-python
ln -sfn "$(pwd)/plugins/ankyr-node" ~/.cursor/plugins/local/ankyr-node
ln -sfn "$(pwd)/plugins/ankyr-web" ~/.cursor/plugins/local/ankyr-web
ln -sfn "$(pwd)/plugins/ankyr-designer" ~/.cursor/plugins/local/ankyr-designer
ln -sfn "$(pwd)/plugins/ankyr-character" ~/.cursor/plugins/local/ankyr-character
ln -sfn "$(pwd)/plugins/ankyr-writing" ~/.cursor/plugins/local/ankyr-writing
ln -sfn "$(pwd)/plugins/ankyr-cpp" ~/.cursor/plugins/local/ankyr-cpp
ln -sfn "$(pwd)/plugins/ankyr-unreal" ~/.cursor/plugins/local/ankyr-unreal
ln -sfn "$(pwd)/plugins/ankyr-animation" ~/.cursor/plugins/local/ankyr-animation
```

Reload the Cursor window. The plugins show up as **Ankyr**, **Ankyr Review**, **Ankyr Git**, **Ankyr Authoring**, **Ankyr Python**, **Ankyr Node**, **Ankyr Web**, **Ankyr Designer**, **Ankyr Writing**, **Ankyr C++**, and **Ankyr Unreal**.

### Team marketplace

1. Cursor **Dashboard → Settings → Plugins**
2. **Team Marketplaces → Import from Repo**
3. Paste `https://github.com/GuyErreich/AI_Agents`
4. Cursor's plugin loader clones **`main`** (it does not honor `/tree/staging` URLs). Production lives on `main`. GitHub's default branch stays **`dev`** for PRs and CD.
5. Enable **Auto Refresh** (requires the [Cursor GitHub App](https://cursor.com/docs/integrations/github) on this repo)

Cursor reads [`.cursor-plugin/marketplace.json`](.cursor-plugin/marketplace.json). Mark **Ankyr** required; mark topical and language plugins required or optional, then save.

### Public marketplace

Submit the repo at [cursor.com/marketplace/publish](https://cursor.com/marketplace/publish). Updates are manually reviewed by Cursor; production tags on `main` are the publish surface (there is no upload package).

## Install in Claude Code

Claude reads the co-located `.claude-plugin/plugin.json` and `hooks/hooks.json` files. Rules are not a plugin component in Claude, so install the generated copies separately.

### Local (this machine)

```bash
/plugin marketplace add /absolute/path/to/AI_Agents
/plugin install ankyr@ankyr
/plugin install ankyr-review@ankyr
```

Then copy the rules for the plugins you installed. Claude reads `.claude/rules/` in a project and `~/.claude/rules/` for every project:

```bash
# User scope
./ankyr install rules --plugin ankyr --plugin ankyr-review

# One project
./ankyr install rules --plugin ankyr --plugin ankyr-review --scope project --project /path/to/project
```

Rule files are copies, never symlinks, because Claude reads `paths` frontmatter from the installed file. The installer refuses to overwrite a rule it does not own and records ownership in `.ankyr-rules.json`; `--check`, `--remove`, and `--restore` work like the skills installer.

### Team marketplace

Add `GuyErreich/AI_Agents#main` as a Claude marketplace, then install the same plugin IDs at user or project scope. Claude keeps its own marketplace cache, so updates arrive through `/plugin update` or marketplace auto-update.

## Install in Codex

Codex reads the portable root `plugin.json` in each plugin directory and the repo marketplace at `.agents/plugins/marketplace.json`. Hooks compile to `.codex-plugin/hooks.json` and stay untrusted until you review them once with `/hooks`.

```bash
codex plugin marketplace add /absolute/path/to/AI_Agents
codex plugin marketplace add GuyErreich/AI_Agents --ref main
codex plugin add ankyr@ankyr
codex plugin add ankyr-review@ankyr
```

Codex copies installed plugins into its cache (`~/.codex/plugins/cache/ankyr/<plugin>/<version>/`), so refresh the marketplace and reinstall after pulling a new release, then start a new session. Always-on rules are generated as `dist/codex/instructions/<plugin>.md` for the `AGENTS.md` chain; subagents are generated as TOML under `dist/codex/agents/<plugin>/` for `~/.codex/agents/` or `.codex/agents/`. Skills marked explicit-only in the canonical tree carry Codex `agents/openai.yaml` metadata that keeps them out of implicit invocation.

## Install in OpenCode

Each plugin ships as a generated OpenCode v2 package under `dist/opencode/<plugin>/` (`package.json`, `index.ts`, bundled skills and hook scripts). Copy the package directory into your project and list the directory in `opencode.jsonc` — a file-path entry is rejected:

```bash
mkdir -p .opencode/plugins
cp -R /absolute/path/to/AI_Agents/dist/opencode/ankyr-review .opencode/plugins/ankyr-review
cp -R /absolute/path/to/AI_Agents/dist/opencode/ankyr .opencode/plugins/ankyr
```

```jsonc
{
  "plugins": ["./.opencode/plugins/ankyr", "./.opencode/plugins/ankyr-review"],
  "instructions": ["/absolute/path/to/AI_Agents/dist/opencode/ankyr/instructions.md"]
}
```

**User scope** (every project): copy the same package directories to `~/.config/opencode/plugins/<plugin>/` and list their absolute directory paths in `~/.config/opencode/opencode.jsonc` — a file-path entry is rejected here too:

```jsonc
{
  "plugins": ["/home/you/.config/opencode/plugins/ankyr"],
  "instructions": ["/home/you/.config/opencode/plugins/ankyr/instructions.md"]
}
```

Start a new OpenCode session to load them. From the checkout, run
`./ankyr doctor --provider opencode --plugin ankyr` for the single-plugin
example above. Repeat `--plugin <name>` for each additional installed Ankyr
plugin, or omit the plugin flags if you installed all of them. With
`ankyr-review` installed, expect exit code 2 if the only issue is the
unavailable PR review loop described below.

The package registers its supported skills and subagents through the v2 plugin API and connects shell and file hooks to the bundled Python scripts. Explicit-only skills use `autoinvoke: false`. For plugins with always-on rules (`ankyr`, `ankyr-designer`, `ankyr-character`, `ankyr-writing`), add the bundled `instructions.md` to the `instructions` config or merge its content into `AGENTS.md`.

The PR review loop requires subagent lifecycle hooks that OpenCode v2 lacks. The review package omits the skill and denies attempts to load it from an older standalone install. The doctor reports the path of any such copy that remains discoverable. Local review remains available. The generated `index.ts` also lists the unavailable session-stop hook. Once the packages are published to npm, OpenCode's package installer can consume them as `opencode-<plugin>`.

## Provider coverage

Run `./ankyr build --report /tmp/ankyr-coverage.json` to see how each source
skill, rule, subagent, hook, and skill resource reaches every provider. Use
`./ankyr build --prune` after a rename or deletion to clear old files from
reserved generated paths. Commit the canonical sources on `dev`. CI checks for
tracked provider output, generates a fresh copy in its checkout, and validates it.
Run `./ankyr build --prune` before using a dev checkout as a local marketplace.
Promotion commits the generated files to `staging` and `main` for their native
marketplaces and release bundles.

Codex bundles rules without a native file trigger as optional guides under
`dist/codex/<plugin>/rules/`. OpenCode packages these under `rules/`. Consult
the guide when its file patterns match the task.

## Release channels

| Channel | Branch | Tags | Purpose |
|---|---|---|---|
| Dev | `dev` | `X.Y.Z-dev` | Integration |
| Staging | `staging` | `X.Y.Z-rc` | Team marketplace preview |
| Production | `main` | `X.Y.Z` | Public + stable team |

[Action-Semver-Control](https://github.com/GuyErreich/Action-Semver-Control) versions and tags `dev`. The promotion workflow prepares and publishes the staging and production trees. See [docs/RELEASE.md](docs/RELEASE.md) for GitHub App secrets, environments, and the release gate.

## Layout

```
marketplace.yaml                  # canonical marketplace metadata (generator input)
.cursor-plugin/marketplace.json   # Cursor GitHub / team import (generated)
.claude-plugin/marketplace.json   # Claude Code marketplace (generated)
scripts/harness/                  # neutral metadata model + provider renderers
scripts/build_harness.py          # generates all provider manifests/hooks/agents/rules/packages
dist/claude/rules/                # generated Claude rule copies (globs → paths)
dist/codex/agents/                # generated Codex subagent TOML files
dist/codex/instructions/          # generated always-on AGENTS.md bundles
.agents/plugins/marketplace.json  # Codex marketplace
dist/opencode/<plugin>/           # generated OpenCode v2 packages (skills, hooks, instructions)
plugins/ankyr/                    # core + floor rules (no hooks/agents)
plugins/ankyr-review/             # review skills, agents, hooks
plugins/ankyr-git/                # CI milestone skills + pr-splitter agent
plugins/ankyr-authoring/          # agent-hierarchy + improvement-protocol
plugins/ankyr-python/             # Python skill + rule
plugins/ankyr-node/               # TypeScript/JavaScript skill + rule
plugins/ankyr-web/                # UI / UX / React / Three.js
plugins/ankyr-designer/           # UI/UX design planning (agent + skill)
plugins/ankyr-character/          # character art, sculpting, fieldbook and review
plugins/ankyr-writing/            # writing skill + always-on rule
evals/ankyr-writing/              # Agent SDK evals for the writing skill (not shipped)
plugins/ankyr-cpp/                # C++20 skill + rule
plugins/ankyr-unreal/             # Unreal Engine 5 skill + rule
plugins/ankyr-animation/          # acting, rigging, motion review and Blender tools
```

## Consuming repos

Keep only the project overlay:

```
AGENT.md tree
.cursor/skills/project/**
.cursor/rules/project/**
scripts/review-lock.py            # optional
```

Do not copy portable plugin `skills/**` or `rules/ankyr/**` into app repos once these plugins are installed — they would load twice.

## Migration from `ai-agents`

This is a breaking rename of the old single plugin.

1. Disable **AI Agents** and remove `~/.cursor/plugins/local/ai-agents`.
2. Enable **Ankyr** (Required) plus topical plugins (`ankyr-review`, `ankyr-git`, `ankyr-authoring`) and the language plugins you need.
3. Skill invocations are prefixed: `/python` is now `/ankyr-python`, `/reviewer` is `/ankyr-reviewer`.
4. Project overlays under `.cursor/skills/project/**` are unchanged and still win.

## Validate (local)

Requires [uv](https://docs.astral.sh/uv/), Python 3.12+, and Node.js on `PATH`. Pytest runs `catalog/catalog.js`.

```bash
uv sync --group dev
uv audit --frozen
./ankyr build --check-source   # feature branches based on dev
./ankyr build --prune
uv run python scripts/sync_version.py --check
./ankyr build --check
./ankyr validate
uv run python scripts/build_catalog.py   # writes site/ (gitignored); open site/index.html
uv run ruff check plugins/ankyr-review/hooks scripts
uv run ruff format --check scripts
uv run pytest
uv run python scripts/release_gate.py   # before promote / production tag
pre-commit run --all-files   # gitleaks, JSON/YAML, ruff
```

CI on `dev` / `staging` / `main` and pull requests runs Gitleaks, Ruff, pytest, plugin validation, `uv audit`, license headers, CodeQL, and Semgrep. Tag pushes run the full **release gate** before creating a GitHub Release.

## Inheritance

Standards resolve project-first: the `AGENT.md` chain, then project rules, then project skills, then the matching Ankyr skill if installed. The first source that speaks wins. Consent, review-gate, and security floors always apply (shipped in core).

Core's `ankyr-engineering` and `ankyr-hierarchy` skills are **defaults**, not authorities. Folder taxonomy lives in `skills/ankyr-hierarchy`. Agent-library container tiers live in the `ankyr-authoring` plugin's `skills/ankyr-agent-hierarchy`. `ankyr-improve-code` (in `ankyr-review`) routes non-diff improvement through the reviewer and `ankyr-ci-local-review-loop`. Skills must not hard-load each other; domain orderings are preferred-if-installed.
