import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { EvalRunResult } from "@grok/agent-sdk/evals";

/** Pass counts for one assertion family in one variant. */
interface Tally {
  passed: number;
  total: number;
}

type FamilyTallies = Map<string, Tally>;

function readResults(dir: string): EvalRunResult[] {
  const path = join(dir, "results.jsonl");
  if (!existsSync(path)) {
    console.error(`no results at ${path} — run agent-sdk eval first`);
    process.exit(1);
  }
  const lines = readFileSync(path, "utf8").split("\n");
  const results: EvalRunResult[] = [];
  let skipped = 0;
  for (const [index, line] of lines.entries()) {
    if (line.trim() === "") {
      continue;
    }
    try {
      results.push(JSON.parse(line) as EvalRunResult);
    } catch {
      // A run interrupted mid-write can leave a truncated final line.
      skipped += 1;
      console.error(`warning: skipped unparseable line ${index + 1} in ${path}`);
    }
  }
  if (results.length === 0) {
    console.error(`no usable results in ${path}`);
    process.exit(1);
  }
  return results;
}

function family(assertionName: string): string {
  const tagged = assertionName.match(/\[([a-z-]+)\]/);
  if (tagged?.[1] !== undefined) {
    return tagged[1];
  }
  if (assertionName.startsWith("loadedSkill(")) {
    return "trigger";
  }
  return assertionName.split("(")[0] ?? assertionName;
}

function tally(results: EvalRunResult[]): FamilyTallies {
  const tallies: FamilyTallies = new Map();
  for (const result of results) {
    if (result.verdict === "skipped") {
      continue;
    }
    for (const assertion of result.assertions) {
      const key = family(assertion.name);
      const entry = tallies.get(key) ?? { passed: 0, total: 0 };
      entry.total += 1;
      entry.passed += assertion.passed ? 1 : 0;
      tallies.set(key, entry);
    }
  }
  return tallies;
}

function rate(entry: Tally | undefined): number | undefined {
  return entry === undefined || entry.total === 0 ? undefined : entry.passed / entry.total;
}

function percent(value: number | undefined): string {
  return value === undefined ? "—" : `${Math.round(value * 100)}%`;
}

function verdicts(results: EvalRunResult[]): Map<string, string> {
  return new Map(results.map((result) => [result.id, result.verdict ?? (result.ok ? "passed" : "failed")]));
}

function main(): void {
  const [withSkillDir, baselineDir] = process.argv.slice(2);
  if (withSkillDir === undefined || baselineDir === undefined) {
    console.error("usage: tsx shared/compare.ts <with-skill-artifacts> <baseline-artifacts>");
    process.exit(2);
  }
  const withSkill = readResults(withSkillDir);
  const baseline = readResults(baselineDir);
  const a = tally(withSkill);
  const b = tally(baseline);

  const families = [...new Set([...a.keys(), ...b.keys()])].sort();
  console.log("| Criterion | With skill | Baseline | Lift |");
  console.log("|---|---|---|---|");
  for (const key of families) {
    const ra = rate(a.get(key));
    const rb = rate(b.get(key));
    const lift = ra !== undefined && rb !== undefined ? `${Math.round((ra - rb) * 100)} pts` : "—";
    console.log(`| ${key} | ${percent(ra)} | ${percent(rb)} | ${lift} |`);
  }

  const va = verdicts(withSkill);
  const vb = verdicts(baseline);
  const ids = [...new Set([...va.keys(), ...vb.keys()])].sort();
  console.log("\n| Case | With skill | Baseline |");
  console.log("|---|---|---|");
  for (const id of ids) {
    console.log(`| ${id} | ${va.get(id) ?? "—"} | ${vb.get(id) ?? "—"} |`);
  }
}

main();
