import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

/** Same model for both variants so the skill is the only difference. */
export const AGENT_MODEL = {
  id: "grok-4.7",
  params: [
    { id: "reasoning_effort", value: "high" },
    { id: "fast", value: "true" },
  ],
};

export const JUDGE_MODEL = "composer-2.5";

export const SKILL_NAME = "writing__ankyr-writing";

export const PLUGIN_PATH = "../../../plugins/ankyr-writing";

const RULE_URL = new URL(
  "../../../plugins/ankyr-writing/rules/ankyr/writing/bottom-line-first.mdc",
  import.meta.url,
);

const BASE_IDENTITY = `# Engineering assistant

You are an AI assistant for a software team. You help with code, git, reviews,
and team communication. Answer in the format the user asks for.`;

/** The shipped always-on rule body, without its frontmatter. */
function alwaysOnRule(): string {
  const text = readFileSync(fileURLToPath(RULE_URL), "utf8");
  return text.replace(/^---\n[\s\S]*?\n---\n/, "").trim();
}

export function baselineInstructions(): string {
  return BASE_IDENTITY;
}

/** Cursor applies plugin rules in the IDE; Agent SDK does not mount them, so inline it. */
export function withSkillInstructions(): string {
  return `${BASE_IDENTITY}\n\n${alwaysOnRule()}`;
}
