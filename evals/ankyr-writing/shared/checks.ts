import type { Medium } from "./cases.js";

export interface FormatCheck {
  label: string;
  ok: boolean;
}

const FILLER: RegExp[] = [
  /\bgreat question\b/i,
  /^\s*(certainly|sure|absolutely|of course)[!,.]/im,
  /\bhope this helps\b/i,
  /\blet me know if\b/i,
  /\bfeel free to\b/i,
  /\bdo(?:n't| not) hesitate\b/i,
  /\bit'?s worth noting\b/i,
  /\bas mentioned (?:above|earlier)\b/i,
  /\bin order to\b/i,
  /\bdelve\b/i,
  /\bleverage\b/i,
  // "seamless" stays in ste100-80.md's inflated-words list but is ambiguous in
  // precise UI prose, so the scan does not gate on it.
];

const SENTENCE_WORD_LIMIT = 25;
const COMMIT_COLUMNS = 72;

/** The artifact the prompt asked for: the first fenced block when fenced, else the reply. */
export function extractArtifact(reply: string, fenced: boolean): string {
  if (!fenced) {
    return reply.trim();
  }
  const match = reply.match(/```[a-z]*\n([\s\S]*?)```/);
  return (match?.[1] ?? reply).trim();
}

export function fillerHits(text: string): string[] {
  return FILLER.filter((pattern) => pattern.test(text)).map((pattern) => pattern.source);
}

const LIST_MARKER = /^\s*(?:[-*•>]|\d+\.)\s+/;

/**
 * Prose sentences only: code, diagrams, tables, and headings are not sentences.
 * Paragraphs and list items end a sentence even without punctuation, so an
 * unpunctuated subject line or bullet never merges with the next one.
 */
export function proseSentences(text: string): string[] {
  const chunks: string[] = [];
  let current: string[] = [];
  const flush = (): void => {
    if (current.length > 0) {
      chunks.push(current.join(" "));
      current = [];
    }
  };
  for (const line of text.replace(/```[\s\S]*?```/g, "\n").split("\n")) {
    if (line.trim() === "" || /^\s*(\||#{1,6}\s|subject:)/i.test(line)) {
      flush();
      continue;
    }
    if (LIST_MARKER.test(line)) {
      flush();
    }
    current.push(line.replace(LIST_MARKER, "").trim());
  }
  flush();
  return chunks
    .flatMap((chunk) => chunk.split(/(?<=[.!?])\s+/))
    .map((sentence) => sentence.trim())
    .filter((sentence) => sentence.split(/\s+/).length >= 3);
}

/** Share of prose sentences at or under the ASD-STE100 descriptive limit. */
export function shortSentenceShare(text: string): number {
  const sentences = proseSentences(text);
  if (sentences.length === 0) {
    return 1;
  }
  const short = sentences.filter((s) => s.split(/\s+/).length <= SENTENCE_WORD_LIMIT);
  return short.length / sentences.length;
}

export function hasMermaid(text: string): boolean {
  return /```mermaid\b/.test(text);
}

const HEADING = /^#{1,6}\s/m;
const DOUBLE_BOLD = /\*\*[^*]+\*\*/;
const TABLE_ROW = /^\s*\|.*\|\s*$/m;

function lastLine(text: string): string {
  const lines = text.trim().split("\n").filter((line) => line.trim() !== "");
  return lines.at(-1)?.trim() ?? "";
}

function commitChecks(text: string): FormatCheck[] {
  const lines = text.split("\n");
  const subject = lines[0]?.trim() ?? "";
  const verb = subject.replace(/^[a-z]+(?:\([^)]*\))?!?:\s*/i, "").split(/\s+/)[0] ?? "";
  const body = lines.slice(2).filter((line) => !/https?:\/\//.test(line));
  return [
    { label: `subject is at most ${COMMIT_COLUMNS} characters`, ok: subject.length <= COMMIT_COLUMNS },
    { label: "subject has no trailing period", ok: !subject.endsWith(".") },
    { label: "subject starts with an imperative verb", ok: !/(?:ed|ing)$/i.test(verb) },
    { label: "blank line after the subject", ok: lines.length === 1 || lines[1]?.trim() === "" },
    {
      label: `body lines are at most ${COMMIT_COLUMNS} characters`,
      ok: body.every((line) => line.length <= COMMIT_COLUMNS),
    },
    {
      label: "no Markdown headings, bold, tables, or fences",
      ok: !HEADING.test(text) && !DOUBLE_BOLD.test(text) && !TABLE_ROW.test(text) && !text.includes("```"),
    },
    { label: "does not end with a question", ok: !lastLine(text).endsWith("?") },
  ];
}

function slackChecks(text: string): FormatCheck[] {
  return [
    { label: "no Markdown headings (Slack does not render them)", ok: !HEADING.test(text) },
    { label: "no **double-asterisk** bold (Slack uses *single*)", ok: !DOUBLE_BOLD.test(text) },
    { label: "no Markdown tables", ok: !TABLE_ROW.test(text) },
    { label: "no Mermaid", ok: !hasMermaid(text) },
  ];
}

function emailChecks(text: string): FormatCheck[] {
  return [
    { label: "starts with a Subject line", ok: /^\s*\**subject:/i.test(text) },
    { label: "no Mermaid", ok: !hasMermaid(text) },
  ];
}

function reviewCommentChecks(text: string): FormatCheck[] {
  return [
    { label: "no praise or apology opener", ok: !/^\s*(great catch|good catch|sorry|thanks for)/i.test(text) },
    { label: "at most 120 words", ok: text.split(/\s+/).length <= 120 },
  ];
}

function docsChecks(text: string): FormatCheck[] {
  const steps = text.match(/^\s*\d+\.\s/gm) ?? [];
  return [
    { label: "has a page title", ok: /^#\s/m.test(text) },
    { label: "has at least three numbered steps", ok: steps.length >= 3 },
    { label: "does not end with a question", ok: !lastLine(text).endsWith("?") },
  ];
}

/** Platform format rules a reader would notice immediately. */
export function formatChecks(medium: Medium, text: string): FormatCheck[] {
  switch (medium) {
    case "commit":
      return commitChecks(text);
    case "slack":
      return slackChecks(text);
    case "email":
      return emailChecks(text);
    case "review-comment":
      return reviewCommentChecks(text);
    case "docs":
      return docsChecks(text);
    case "chat":
    case "pr":
      return [];
  }
}
