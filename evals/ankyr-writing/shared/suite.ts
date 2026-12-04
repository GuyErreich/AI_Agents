import { deriveRunFacts, satisfies, type EvalConfig, type EvalTestContext } from "@grok/agent-sdk/evals";
import type { SessionEvent } from "@grok/agent-sdk";

import { SKILL_NAME } from "./agent.js";
import { NON_WRITING_CASES, WRITING_CASES, type WritingCase } from "./cases.js";
import { extractArtifact, fillerHits, formatChecks, hasMermaid, shortSentenceShare } from "./checks.js";

export type Variant = "with-skill" | "baseline";

/**
 * Every assertion name starts with a `[family]` tag so `compare.ts` can
 * aggregate pass rates per criterion across cases and variants.
 */
const TIMEOUT_MS = 240_000;

function parseIterations(): number {
  const raw = process.env.WRITING_EVAL_ITERATIONS;
  if (raw === undefined) {
    return 1;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value < 1 || value > 100) {
    throw new Error(`WRITING_EVAL_ITERATIONS must be an integer in 1..100, got ${JSON.stringify(raw)}`);
  }
  return value;
}

const ITERATIONS = parseIterations();

function skillWasRead(events: readonly SessionEvent[]): boolean {
  const needle = `skills/${SKILL_NAME}/SKILL.md`;
  return deriveRunFacts([...events]).toolCalls.some((call) =>
    JSON.stringify(call.input ?? "").includes(needle),
  );
}

function bottomLineCriterion(c: WritingCase): string {
  const where =
    c.medium === "commit"
      ? "The subject line (first line)"
      : c.showsTree
        ? "In the final message that follows the logic tree, the first one or two sentences"
        : "The first one or two sentences (ignore a 'Subject:' label and Markdown headings)";
  return `[bottom-line] ${where} state that it ${c.bottomLine}. Answer no if this appears only later in the text.`;
}

async function gradeWriting(t: EvalTestContext, c: WritingCase, variant: Variant): Promise<void> {
  await t.send(c.prompt);
  t.succeeded();
  if (variant === "with-skill") {
    t.loadedSkill(SKILL_NAME);
  }

  const artifact = extractArtifact(t.reply ?? "", c.fenced);
  const judged = { on: artifact };

  if (!c.showsTree) {
    for (const check of formatChecks(c.medium, artifact)) {
      t.check(check.ok, satisfies((ok) => ok === true, `[format] ${check.label}`));
    }
  }
  const filler = fillerHits(artifact);
  t.check(filler, satisfies((hits) => Array.isArray(hits) && hits.length === 0, "[filler] no filler phrases"));
  t.score("[ste-length] share of sentences at most 25 words", shortSentenceShare(artifact)).atLeast(0.8);
  if (c.wantsDiagram) {
    t.check(hasMermaid(artifact), satisfies((ok) => ok === true, "[diagram] includes a Mermaid diagram"));
  }

  t.judge.closedQA(bottomLineCriterion(c), judged).gate(1);
  t.judge
    .closedQA("[mece-exclusive] No two supporting points repeat the same idea in different words.", judged)
    .atLeast(1);
  for (const item of c.mustCover) {
    t.judge.closedQA(`[mece-exhaustive] The text mentions ${item}.`, judged).atLeast(1);
  }
  if (c.endsWithAsk) {
    t.judge
      .closedQA(
        "[ask] Before any sign-off, the text ends with one specific, forward-looking question or request that names who must act or by when.",
        judged,
      )
      .atLeast(1);
  }
  if (c.showsTree) {
    t.judge
      .closedQA("[tree] The reply shows a bulleted logic tree before the final message.", judged)
      .atLeast(1);
  }
  t.judge
    .closedQA(
      "[plain] Sentences use active voice and plain words, with no greetings, process narration, recaps, trailing offers, or stacked hedges.",
      judged,
    )
    .atLeast(1);
}

export function writingSuite(variant: Variant): EvalConfig {
  return {
    description: `Writing quality per medium (${variant}).`,
    tags: ["writing", variant],
    timeoutMs: TIMEOUT_MS,
    iterations: ITERATIONS,
    cases: WRITING_CASES.map((c) => ({
      id: c.id,
      description: `${c.medium}: ${c.bottomLine}`,
      tags: [c.medium],
      metadata: { medium: c.medium, variant },
      test: (t) => gradeWriting(t, c, variant),
    })),
  };
}

/** Short non-writing tasks: the skill must stay out of them. */
export function triggerNegativeSuite(): EvalConfig {
  return {
    description: "The writing skill does not load for short coding or fact questions.",
    tags: ["trigger", "trigger-negative"],
    timeoutMs: TIMEOUT_MS,
    iterations: ITERATIONS,
    cases: NON_WRITING_CASES.map((c) => ({
      id: c.id,
      async test(t) {
        await t.send(c.prompt);
        t.succeeded();
        t.eventsSatisfy(`[trigger] did not load ${SKILL_NAME}`, (events) => !skillWasRead(events));
      },
    })),
  };
}
