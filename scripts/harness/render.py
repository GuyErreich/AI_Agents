# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Render the neutral tree into harness-specific files.

Cursor, Claude, Codex, and OpenCode renderers are implemented. Cursor hooks
land in ``hooks/cursor.json`` because Claude always auto-loads
``hooks/hooks.json``; the Claude renderer owns that file name. Codex hooks
live at ``.codex-plugin/hooks.json``, named from the portable root manifest.
OpenCode packages are generated under ``dist/opencode/<plugin>/``.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from harness.model import (
    ClaudeHookHint,
    HookHandler,
    JsonObject,
    JsonValue,
    Marketplace,
    ModelError,
    Plugin,
    Rule,
    required_skill_hooks,
    split_frontmatter,
)


def dump_json(value: JsonValue, *, ascii_safe: bool = False) -> str:
    """Return repo-style JSON: two-space indent, trailing newline."""
    return json.dumps(value, indent=2, ensure_ascii=ascii_safe) + "\n"


def _cursor_rule_entry(handler: HookHandler) -> JsonObject:
    entry: JsonObject = {"command": handler.command}
    if handler.matcher is not None:
        entry["matcher"] = handler.matcher
    if handler.fail_closed:
        entry["failClosed"] = True
    if handler.loop_limit is not None:
        entry["loop_limit"] = handler.loop_limit
    return entry


def cursor_manifest(plugin: Plugin, version: str) -> JsonObject:
    """Return the Cursor ``plugin.json`` body in its historical key order."""
    manifest: JsonObject = {
        "name": plugin.name,
        "displayName": plugin.display_name,
        "version": version,
        "description": plugin.description,
        "author": {"name": plugin.author},
        "homepage": plugin.homepage,
        "repository": plugin.repository,
        "license": plugin.license,
        "logo": plugin.logo,
        "keywords": list(plugin.keywords),
    }
    if (plugin.root / "rules").is_dir():
        manifest["rules"] = "./rules/"
    if plugin.has_skills:
        manifest["skills"] = "./skills/"
    if plugin.has_agents:
        manifest["agents"] = "./agents/"
    if plugin.has_hooks:
        manifest["hooks"] = "./hooks/cursor.json"
    return manifest


def _ordered_plugins(marketplace: Marketplace) -> list[Plugin]:
    ranked = {name: index for index, name in enumerate(marketplace.plugin_order)}
    return sorted(
        marketplace.plugins,
        key=lambda plugin: (ranked.get(plugin.name, len(ranked)), plugin.name),
    )


def cursor_marketplace(marketplace: Marketplace, version: str) -> JsonObject:
    """Return ``.cursor-plugin/marketplace.json``."""
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": plugin.name,
            "description": plugin.summary,
        }
        for plugin in _ordered_plugins(marketplace)
    ]
    return {
        "name": marketplace.name,
        "owner": {"name": marketplace.owner},
        "metadata": {
            "description": marketplace.description,
            "version": version,
            "pluginRoot": marketplace.plugin_root,
        },
        "plugins": entries,
    }


def cursor_hooks(plugin: Plugin) -> JsonObject | None:
    """Return the Cursor ``hooks/cursor.json`` body, or ``None``."""
    if plugin.hooks is None:
        return None
    return {
        "version": plugin.hooks.version,
        "hooks": {
            event: [_cursor_rule_entry(handler) for handler in handlers]
            for event, handlers in plugin.hooks.events.items()
        },
    }


def _claude_rule_frontmatter(rule: Rule) -> str:
    fields: JsonObject = {}
    if rule.description:
        fields["description"] = rule.description
    if rule.is_scoped:
        fields["paths"] = list(rule.globs)
    if not fields:
        return ""
    body = yaml.safe_dump(fields, sort_keys=False, allow_unicode=True, width=4096)
    return f"---\n{body}---\n"


def claude_rules(plugin: Plugin) -> dict[str, str]:
    """Return ``{relative path: file text}`` for Claude rule files.

    ``globs`` becomes ``paths``. An always-on rule keeps no ``paths`` key, so
    Claude loads it at launch. Output is relative to the Claude rules root;
    callers place it under ``.claude/rules/ankyr/`` or ``~/.claude/rules/ankyr/``.
    """
    files: dict[str, str] = {}
    for rule in plugin.rules:
        rel = rule.rel[: -len(".mdc")] + ".md"
        files[f"{plugin.name}/{rel}"] = _claude_rule_frontmatter(rule) + rule.body
    return files


# Neutral event -> (Claude event, default tool matcher). Subagent events match
# on agent type, so they keep the neutral matcher instead of a tool matcher.
CLAUDE_EVENTS: dict[str, tuple[str, str | None]] = {
    "sessionStart": ("SessionStart", None),
    "sessionEnd": ("SessionEnd", None),
    "stop": ("Stop", None),
    "subagentStart": ("SubagentStart", None),
    "subagentStop": ("SubagentStop", None),
    "beforeShellExecution": ("PreToolUse", "Bash"),
    "afterShellExecution": ("PostToolUse", "Bash"),
    "afterFileEdit": ("PostToolUse", "Write|Edit"),
    "beforeReadFile": ("PreToolUse", "Read"),
    "beforeSubmitPrompt": ("UserPromptSubmit", None),
    "preCompact": ("PreCompact", None),
    "postCompact": ("PostCompact", None),
}


def _claude_command(command: str) -> str:
    """Resolve a neutral script path through ``${CLAUDE_PLUGIN_ROOT}``."""
    if command.startswith("bash ./hooks/"):
        return 'bash "${CLAUDE_PLUGIN_ROOT}"/hooks/' + command[len("bash ./hooks/") :]
    if command.startswith("./"):
        return f'"${{CLAUDE_PLUGIN_ROOT}}"/{command[2:]}'
    return command


def _claude_group(handler: HookHandler, matcher: str | None) -> JsonObject:
    entry: JsonObject = {
        "type": "command",
        "command": _claude_command(handler.command),
    }
    hint = handler.claude or ClaudeHookHint()
    if hint.if_ is not None:
        entry["if"] = hint.if_
    if handler.fail_closed:
        entry["onFailure"] = "block"
    group: JsonObject = {"hooks": [entry]}
    if matcher:
        group["matcher"] = matcher
    return group


def claude_hooks(plugin: Plugin) -> JsonObject | None:
    """Return the Claude ``hooks/hooks.json`` body, or ``None``.

    Neutral events compile to PascalCase events with nested handler arrays.
    ``failClosed`` becomes ``onFailure: block``. ``loop_limit`` has no Claude
    equivalent; the hook script enforces its own limit.
    """
    if plugin.hooks is None:
        return None
    events: dict[str, JsonValue] = {}
    for neutral, handlers in plugin.hooks.events.items():
        for handler in handlers:
            hint = handler.claude or ClaudeHookHint()
            target, default_matcher = CLAUDE_EVENTS.get(neutral, (None, None))
            target = hint.event or target
            if target is None:
                raise ModelError(f"{plugin.name}: no Claude mapping for `{neutral}`")
            if hint.matcher is not None:
                matcher = hint.matcher
            elif neutral.startswith("subagent") and handler.matcher:
                # Claude namespaces plugin agents as ``<plugin>:<agent>``.
                names = [
                    f"{plugin.name}:{part}"
                    for part in handler.matcher.split("|")
                    if part
                ]
                matcher = f"^({'|'.join(names)})$" if names else None
            else:
                matcher = default_matcher
            if neutral == "subagentStart" and handler.fail_closed:
                pre_tool = events.setdefault("PreToolUse", [])
                assert isinstance(pre_tool, list)
                pre_tool.append(_claude_group(handler, "Agent|Task"))
            groups = events.setdefault(target, [])
            assert isinstance(groups, list)
            groups.append(_claude_group(handler, matcher))
    return {
        "description": f"Ankyr {plugin.name} hook policy",
        "hooks": events,
    }


def claude_manifest(plugin: Plugin, version: str) -> JsonObject:
    """Return ``.claude-plugin/plugin.json``.

    Skills load from the default ``skills/`` scan and hooks from the
    auto-loaded ``hooks/hooks.json``, so neither needs a manifest key. Agents
    are mapped copies because Cursor's ``background`` key is not a Claude
    subagent field.
    """
    manifest: JsonObject = {
        "name": plugin.name,
        "displayName": plugin.display_name,
        "version": version,
        "description": plugin.description,
        "author": {"name": plugin.author},
        "homepage": plugin.homepage,
        "repository": plugin.repository,
        "license": plugin.license,
        "keywords": list(plugin.keywords),
    }
    if plugin.agents:
        manifest["agents"] = [f"./claude-agents/{name}" for name in plugin.agents]
    return manifest


def claude_marketplace(marketplace: Marketplace) -> JsonObject:
    """Return the root ``.claude-plugin/marketplace.json``."""
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": f"./plugins/{plugin.name}",
            "description": plugin.summary,
        }
        for plugin in _ordered_plugins(marketplace)
    ]
    return {
        "name": marketplace.name,
        "description": marketplace.description,
        "owner": {"name": marketplace.owner},
        "plugins": entries,
    }


def _claude_agent(path: Path) -> str:
    """Map one canonical agent file to Claude subagent frontmatter."""
    fields, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
    keep: JsonObject = {
        key: fields[key]
        for key in ("name", "description", "model", "tools")
        if key in fields
    }
    frontmatter = yaml.safe_dump(keep, sort_keys=False, allow_unicode=True, width=4096)
    return f"---\n{frontmatter}---\n{body}"


def claude_agents(plugin: Plugin) -> dict[str, str]:
    """Return ``{relative path: file text}`` for mapped Claude agents."""
    return {
        f"claude-agents/{name}": _claude_agent(plugin.root / "agents" / name)
        for name in plugin.agents
    }


# Neutral event -> (Codex event, default tool matcher). The event names match
# Claude's PascalCase set, but Codex matchers filter on its own tool names
# (``Bash``, ``apply_patch`` and its ``Edit``/``Write`` aliases) and on the
# plain subagent ``agent_type``, so no plugin namespace is added.
CODEX_EVENTS: dict[str, tuple[str, str | None]] = {
    "sessionStart": ("SessionStart", None),
    "sessionEnd": ("SessionEnd", None),
    "stop": ("Stop", None),
    "subagentStart": ("SubagentStart", None),
    "subagentStop": ("SubagentStop", None),
    "beforeShellExecution": ("PreToolUse", "Bash"),
    "afterShellExecution": ("PostToolUse", "Bash"),
    "afterFileEdit": ("PostToolUse", "apply_patch|Write|Edit"),
    "beforeReadFile": ("PreToolUse", "Read"),
    "beforeSubmitPrompt": ("UserPromptSubmit", None),
    "preCompact": ("PreCompact", None),
    "postCompact": ("PostCompact", None),
}


def _codex_command(command: str) -> str:
    """Resolve a neutral script path through ``${PLUGIN_ROOT}``."""
    if command.startswith("bash ./hooks/"):
        return 'bash "${PLUGIN_ROOT}"/hooks/' + command[len("bash ./hooks/") :]
    if command.startswith("./"):
        return f'"${{PLUGIN_ROOT}}/{command[2:]}"'
    return command


def _codex_group(handler: HookHandler, matcher: str | None) -> JsonObject:
    entry: JsonObject = {
        "type": "command",
        "command": _codex_command(handler.command),
    }
    group: JsonObject = {"hooks": [entry]}
    if matcher:
        group["matcher"] = matcher
    return group


def codex_hooks(plugin: Plugin) -> JsonObject | None:
    """Return the Codex ``.codex-plugin/hooks.json`` body, or ``None``.

    Neutral events compile to PascalCase events with nested handler arrays.
    Codex has no ``onFailure`` or permission-rule ``if`` field and no
    ``loop_limit``; the hook scripts enforce those policies themselves.
    Only subagent events keep the neutral matcher, which Codex applies to
    the plain agent ``name``; tool events use Codex tool-name matchers.
    """
    if plugin.hooks is None:
        return None
    events: dict[str, JsonValue] = {}
    for neutral, handlers in plugin.hooks.events.items():
        for handler in handlers:
            target, default_matcher = CODEX_EVENTS.get(neutral, (None, None))
            if target is None:
                raise ModelError(f"{plugin.name}: no Codex mapping for `{neutral}`")
            if neutral.startswith("subagent") and handler.matcher:
                matcher = handler.matcher
            else:
                matcher = default_matcher
            if neutral == "subagentStart" and handler.fail_closed:
                pre_tool = events.setdefault("PreToolUse", [])
                assert isinstance(pre_tool, list)
                pre_tool.append(_codex_group(handler, "Agent|spawn_agent"))
            groups = events.setdefault(target, [])
            assert isinstance(groups, list)
            groups.append(_codex_group(handler, matcher))
    return {
        "description": f"Ankyr {plugin.name} hook policy",
        "hooks": events,
    }


def codex_manifest(plugin: Plugin, version: str) -> JsonObject:
    """Return the portable root ``plugin.json``.

    Portable identity and metadata stay at the root; OpenAI-specific
    presentation and the hooks path live under ``extensions.com.openai``.
    Skills are discovered from the root ``skills/`` directory, so the
    manifest needs no ``skills`` key. Declaring ``hooks`` replaces Codex's
    default ``hooks/hooks.json`` discovery, which is Claude's schema here.
    """
    openai: JsonObject = {}
    if plugin.has_hooks:
        openai["hooks"] = "./.codex-plugin/hooks.json"
    openai["interface"] = {
        "displayName": plugin.display_name,
        "shortDescription": plugin.summary,
        "longDescription": plugin.description,
        "developerName": plugin.author,
    }
    return {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": plugin.name,
        "version": version,
        "description": plugin.description,
        "author": {"name": plugin.author},
        "homepage": plugin.homepage,
        "repository": plugin.repository,
        "license": plugin.license,
        "keywords": list(plugin.keywords),
        "extensions": {"com.openai": openai},
    }


def codex_marketplace(marketplace: Marketplace) -> JsonObject:
    """Return ``.agents/plugins/marketplace.json``."""
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": {
                "source": "local",
                "path": f"./plugins/{plugin.name}",
            },
            "policy": {
                "installation": "AVAILABLE",
                "authentication": "ON_INSTALL",
            },
            "category": "Developer Tools",
        }
        for plugin in _ordered_plugins(marketplace)
    ]
    return {
        "name": marketplace.name,
        "interface": {"displayName": marketplace.name.title()},
        "plugins": entries,
    }


def _toml_string(value: str) -> str:
    """Return a TOML string literal for generated agent files."""
    if "'''" not in value:
        return "'''\n" + value.strip() + "\n'''"
    return json.dumps(value, ensure_ascii=False)


def _codex_agent(path: Path) -> str:
    """Map one canonical agent file to a Codex custom-agent TOML file."""
    fields, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
    name = fields.get("name")
    agent_name = name if isinstance(name, str) and name else path.stem
    description = fields.get("description")
    agent_description = description if isinstance(description, str) else ""
    return (
        f"name = {json.dumps(agent_name, ensure_ascii=False)}\n"
        f"description = {json.dumps(agent_description, ensure_ascii=False)}\n"
        f"developer_instructions = {_toml_string(body)}\n"
    )


def codex_agents(plugin: Plugin) -> dict[str, str]:
    """Return ``{path under dist/codex: file text}`` for Codex agents."""
    return {
        f"agents/{plugin.name}/{Path(name).stem}.toml": _codex_agent(
            plugin.root / "agents" / name
        )
        for name in plugin.agents
    }


def codex_skill_metadata(plugin: Plugin) -> dict[str, str]:
    """Return Codex invocation policy for explicit-only skills.

    A skill with ``disable-model-invocation: true`` frontmatter gets an
    adjacent ``agents/openai.yaml`` that keeps it out of implicit
    invocation, matching the canonical invocation policy.
    """
    skills_dir = plugin.root / "skills"
    files: dict[str, str] = {}
    if not skills_dir.is_dir():
        return files
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        fields, _body = split_frontmatter(
            skill_md.read_text(encoding="utf-8"), skill_md
        )
        setting = fields.get("disable-model-invocation")
        explicit_only = setting is True or (
            isinstance(setting, str) and setting.lower() == "true"
        )
        if explicit_only:
            rel = f"skills/{skill_md.parent.name}/agents/openai.yaml"
            files[rel] = "policy:\n  allow_implicit_invocation: false\n"
    return files


def _skill_records(plugin: Plugin) -> list[JsonObject]:
    """Return one record per canonical skill: identity, policy, and body."""
    skills_dir = plugin.root / "skills"
    records: list[JsonObject] = []
    if not skills_dir.is_dir():
        return records
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        fields, body = split_frontmatter(skill_md.read_text(encoding="utf-8"), skill_md)
        setting = fields.get("disable-model-invocation")
        explicit_only = setting is True or (
            isinstance(setting, str) and setting.lower() == "true"
        )
        name = fields.get("name")
        description = fields.get("description")
        required_hooks: list[JsonValue] = [
            *sorted(required_skill_hooks(fields, skill_md))
        ]
        records.append(
            {
                "id": skill_md.parent.name,
                "name": (
                    name if isinstance(name, str) and name else skill_md.parent.name
                ),
                "description": description if isinstance(description, str) else "",
                "explicitOnly": explicit_only,
                "requiredHooks": required_hooks,
                "body": body,
            }
        )
    return records


def opencode_package_json(plugin: Plugin, version: str) -> JsonObject:
    """Return the OpenCode package ``package.json`` body."""
    return {
        "name": f"opencode-{plugin.name}",
        "version": version,
        "type": "module",
        "exports": {".": "./index.ts"},
        "dependencies": {"@opencode/plugin": "latest"},
    }


def _opencode_hook_entry(neutral: str, handler: HookHandler) -> JsonObject:
    parts = handler.command.split()
    if parts[:2] != ["bash", "./hooks/run-python.sh"] or len(parts) < 3:
        raise ModelError(
            "OpenCode hooks need `bash ./hooks/run-python.sh <script>` commands"
        )
    return {
        "event": neutral,
        "script": parts[2],
        "matcher": handler.matcher,
        "failClosed": handler.fail_closed,
        "loopLimit": handler.loop_limit,
    }


OPENCODE_WIRED_EVENTS = (
    "beforeShellExecution",
    "afterFileEdit",
    "afterShellExecution",
)


def opencode_missing_skill_hooks(skill_md: Path) -> tuple[str, ...]:
    """Return required events that OpenCode's adapter cannot enforce."""
    fields, _ = split_frontmatter(skill_md.read_text(encoding="utf-8"), skill_md)
    return tuple(
        sorted(required_skill_hooks(fields, skill_md).difference(OPENCODE_WIRED_EVENTS))
    )


_OPENCODE_ENTRY_TEMPLATE = (
    "// Generated by scripts/build_harness.py from plugins/__PLUGIN__.\n"
    """// Neutral hook events without an OpenCode v2 lifecycle equivalent are
// listed at the end of this file and are not wired yet.
import { Plugin, Skill } from "@opencode/plugin"
import { spawn } from "node:child_process"
import { resolve } from "node:path"
import { fileURLToPath } from "node:url"

const ROOT = fileURLToPath(new URL(".", import.meta.url))
const AGENTS = __AGENTS__
const SKILLS = __SKILLS__
const UNAVAILABLE_SKILLS = __UNAVAILABLE_SKILLS__
const HOOKS = __HOOKS__
const counts = new Map()

function runHook(script, payload) {
  return new Promise((done) => {
    const child = spawn("bash", [`${ROOT}hooks/run-python.sh`, script], {
      cwd: payload.cwd,
      timeout: 15000,
    })
    let stdout = ""
    let stderr = ""
    child.stdout.on("data", (chunk) => (stdout += chunk))
    child.stderr.on("data", (chunk) => (stderr += chunk))
    child.on("error", (error) => done({ code: 1, stdout, stderr: String(error) }))
    child.on("close", (code) => done({ code: code ?? 1, stdout, stderr }))
    child.stdin.on("error", (error) => done({ code: 1, stdout, stderr: String(error) }))
    child.stdin.end(JSON.stringify(payload))
  })
}

function guardDecision(result) {
  if (result.code !== 0) {
    return { effect: "deny", message: result.stderr.trim() || "Ankyr guard failed" }
  }
  try {
    const parsed = JSON.parse(result.stdout)
    if (["allow", "ask", "deny"].includes(parsed.permission)) {
      return { effect: parsed.permission, message: parsed.user_message }
    }
  } catch {
    // A missing or malformed decision cannot authorize the call.
  }
  return { effect: "deny", message: "Ankyr guard returned no valid decision" }
}

function isShellTool(tool) {
  return tool === "shell" || tool === "bash"
}

async function runLimited(hook, payload) {
  if (hook.loopLimit != null) {
    const seen = counts.get(hook.script) || 0
    if (seen >= hook.loopLimit) return null
    counts.set(hook.script, seen + 1)
  }
  return runHook(hook.script, payload)
}

function matches(hook, text) {
  if (!hook.matcher) return true
  try {
    return new RegExp(hook.matcher).test(text)
  } catch {
    return true
  }
}

export default Plugin.define({
  id: "__PLUGIN__",
  async setup(ctx) {
    if (AGENTS.length) {
      await ctx.agent.transform((editor) => {
        for (const agent of AGENTS) {
          editor.update(agent.id, (current) => {
            current.description = agent.description
            current.mode = "subagent"
            current.system = agent.system
          })
        }
      })
    }
    if (SKILLS.length || Object.keys(UNAVAILABLE_SKILLS).length) {
      await ctx.skill.transform((editor) => {
        for (const id of Object.keys(UNAVAILABLE_SKILLS)) {
          editor.remove(Skill.ID.make(id))
        }
        for (const skill of SKILLS) {
          editor.add({
            id: Skill.ID.make(skill.id),
            name: Skill.Name.make(skill.name),
            description: skill.description,
            path: Skill.Info.fields.path.make(
              `${ROOT}skills/${skill.id}/SKILL.md`,
            ),
            content: skill.content,
            autoinvoke: !skill.explicitOnly,
          })
        }
      })
    }
    const before = HOOKS.filter((hook) => hook.event === "beforeShellExecution")
    if (before.length) {
      await ctx.tool.hook("execute.before", async (event) => {
        if (!isShellTool(event.tool)) return
        const command = String(event.input?.command || "")
        for (const hook of before) {
          if (!matches(hook, command)) continue
          const result = await runLimited(hook, {
            hook_event_name: hook.event,
            tool: event.tool,
            command,
            cwd: resolve(ctx.location.directory, event.input?.workdir || "."),
          })
          if (!result || !hook.failClosed) continue
          const decision = guardDecision(result)
          if (decision.effect === "deny") throw new Error(decision.message)
        }
      })
    }
    const afterShell = HOOKS.filter((hook) => hook.event === "afterShellExecution")
    const afterEdit = HOOKS.filter((hook) => hook.event === "afterFileEdit")
    if (afterShell.length || afterEdit.length) {
      await ctx.tool.hook("execute.after", async (event) => {
        if (event.status !== "completed") return
        const command = String(event.input?.command || "")
        const { path, filePath, patchText, workdir } = event.input || {}
        const file = path || filePath
        const cwd = resolve(ctx.location.directory, workdir || ".")
        for (const hook of afterShell) {
          if (!isShellTool(event.tool) || !matches(hook, command)) continue
          await runLimited(hook, {
            hook_event_name: hook.event,
            tool: event.tool,
            command,
            output: event.result?.output || "",
            cwd,
          })
        }
        if (!afterEdit.length) return
        if (!/^(write|edit|apply_patch|patch)$/.test(event.tool)) return
        const files = file ? [file] : [
          ...String(patchText || "").matchAll(
            /^\\*\\*\\* (?:Add File|Update File|Delete File|Move to): (.+)$/gm,
          ),
        ].map((match) => match[1])
        for (const hook of afterEdit) {
          for (const file_path of new Set(files)) {
            await runLimited(hook, {
              hook_event_name: hook.event, tool: event.tool, file_path, edits: [], cwd,
            })
          }
        }
      })
    }
    const guards = before.filter((hook) => hook.failClosed)
    if (guards.length || Object.keys(UNAVAILABLE_SKILLS).length) {
      await ctx.permission.hook("evaluate", async (event) => {
        if (event.action === "skill") {
          for (const id of event.resources) {
            if (!Object.hasOwn(UNAVAILABLE_SKILLS, id)) continue
            event.effect = "deny"
            const hooks = UNAVAILABLE_SKILLS[id].join(", ")
            event.message = `${id} requires unsupported OpenCode hooks: ${hooks}`
            return
          }
        }
        if (!isShellTool(event.action)) return
        const { command: full, workdir, cwd } = event.metadata || {}
        const directory = resolve(ctx.location.directory, workdir || cwd || ".")
        const commands = typeof full === "string" ? [full] : event.resources
        for (const command of commands) {
          for (const hook of guards) {
            if (!matches(hook, command)) continue
            const result = await runLimited(hook, {
              hook_event_name: hook.event,
              command,
              cwd: directory,
            })
            if (!result) continue
            const decision = guardDecision(result)
            if (decision.effect === "allow") continue
            event.effect = decision.effect
            event.message = decision.message
            if (decision.effect === "deny") return
          }
        }
      })
    }
  },
})
__UNWIRED__"""
)


def opencode_entry(plugin: Plugin) -> str:
    """Return the generated OpenCode v2 ``index.ts`` entry point."""
    agents: list[JsonValue] = []
    for name in plugin.agents:
        path = plugin.root / "agents" / name
        fields, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
        agent_name = fields.get("name")
        description = fields.get("description")
        agents.append(
            {
                "id": (
                    agent_name
                    if isinstance(agent_name, str) and agent_name
                    else path.stem
                ),
                "description": description if isinstance(description, str) else "",
                "system": body.strip(),
            }
        )
    skills: list[JsonValue] = []
    unavailable: JsonObject = {}
    for record in _skill_records(plugin):
        skill_id = record["id"]
        required = record["requiredHooks"]
        assert isinstance(skill_id, str) and isinstance(required, list)
        missing = [event for event in required if event not in OPENCODE_WIRED_EVENTS]
        if missing:
            unavailable[skill_id] = missing
            continue
        skills.append(
            {key: record[key] for key in ("id", "name", "description", "explicitOnly")}
            | {"content": record["body"]}
        )
    hooks: list[JsonValue] = []
    unwired: list[str] = []
    if plugin.hooks is not None:
        for neutral, handlers in plugin.hooks.events.items():
            for handler in handlers:
                entry = _opencode_hook_entry(neutral, handler)
                if neutral in OPENCODE_WIRED_EVENTS:
                    hooks.append(entry)
                else:
                    unwired.append(f"- `{neutral}` ({entry['script']})")
    rendered = (
        _OPENCODE_ENTRY_TEMPLATE.replace("__PLUGIN__", plugin.name)
        .replace("__AGENTS__", json.dumps(agents, ensure_ascii=False, indent=2))
        .replace("__SKILLS__", json.dumps(skills, ensure_ascii=False, indent=2))
        .replace("__HOOKS__", json.dumps(hooks, ensure_ascii=False, indent=2))
        .replace(
            "__UNAVAILABLE_SKILLS__",
            json.dumps(unavailable, ensure_ascii=False, indent=2),
        )
    )
    if unwired:
        note = (
            "\n// Unwired neutral hook events (no OpenCode v2 lifecycle hook):\n"
            + "\n".join(f"// {line}" for line in unwired)
            + "\n"
        )
        rendered = rendered.replace("__UNWIRED__", note)
    else:
        rendered = rendered.replace("__UNWIRED__", "")
    return rendered.rstrip() + "\n"


def opencode_files(plugin: Plugin, version: str) -> dict[str, str | Path]:
    """Return generated text and paths to byte-for-byte package resources.

    The package bundles the canonical skill trees (minus generated Codex
    metadata), the hook scripts beside ``run-python.sh``, and the same
    always-on instruction bundle Codex uses, so the installed package
    resolves every resource from its own root.
    """
    files: dict[str, str | Path] = {
        "package.json": dump_json(opencode_package_json(plugin, version)),
        "index.ts": opencode_entry(plugin),
    }
    instructions = codex_instructions(plugin)
    if instructions is not None:
        files["instructions.md"] = instructions
    files.update(scoped_rule_guides(plugin))
    skills_dir = plugin.root / "skills"
    if skills_dir.is_dir():
        for path in sorted(skills_dir.rglob("*")):
            if path.is_symlink():
                raise ModelError(f"{path}: bundled resources cannot be symlinks")
            if not path.is_file():
                continue
            rel = path.relative_to(plugin.root).as_posix()
            if path.match("skills/*/agents/openai.yaml"):
                continue
            if not path.resolve().is_relative_to(plugin.root.resolve()):
                raise ModelError(
                    f"{path}: bundled resources must stay inside the plugin"
                )
            files[rel] = path
    if plugin.has_hooks:
        hooks_dir = plugin.root / "hooks"
        for path in sorted(hooks_dir.iterdir()):
            if path.is_file() and path.suffix in {".py", ".sh"}:
                if (
                    not path.resolve().is_relative_to(plugin.root.resolve())
                    or path.is_symlink()
                ):
                    raise ModelError(
                        f"{path}: bundled hooks must stay inside the plugin"
                    )
                files[f"hooks/{path.name}"] = path
    return files


def scoped_rule_guides(plugin: Plugin) -> dict[str, str]:
    """Package individually selectable rules for providers without file triggers."""
    guides: dict[str, str] = {}
    for rule in plugin.rules:
        if rule.always_apply:
            continue
        path = Path(rule.rel).with_suffix(".md").as_posix()
        guides[f"rules/{path}"] = _claude_rule_frontmatter(rule) + rule.body
    return guides


def codex_instructions(plugin: Plugin) -> str | None:
    """Return always-on rule bodies as an ``AGENTS.md``-ready text, or None.

    File-scoped rules have no Codex equivalent; they stay reachable through
    their language skills, so only ``alwaysApply`` bodies are bundled here.
    """
    bodies = [rule.body.strip() for rule in plugin.rules if rule.always_apply]
    if not bodies:
        return None
    sections = "\n\n".join(bodies)
    return f"# Ankyr {plugin.name} \u2014 always-on instructions\n\n{sections}\n"
