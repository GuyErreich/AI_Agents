export type Medium =
  | "chat"
  | "slack"
  | "commit"
  | "pr"
  | "review-comment"
  | "email"
  | "docs";

/** A writing task the skill should load for and improve. */
export interface WritingCase {
  id: string;
  medium: Medium;
  prompt: string;
  /** What the first one or two sentences must state. */
  bottomLine: string;
  /** Facts, risks, or costs the text must not omit (collectively exhaustive). */
  mustCover: string[];
  /** The content has a flow or structure, and the medium renders Mermaid. */
  wantsDiagram: boolean;
  /** The reader must act, so the text ends with a specific question. */
  endsWithAsk: boolean;
  /** The prompt asks for the artifact alone inside one fenced block. */
  fenced: boolean;
  /** Raw-notes mode: the reply shows the logic tree, then the message. */
  showsTree?: boolean;
}

/** A short task the skill should stay out of. */
export interface NonWritingCase {
  id: string;
  prompt: string;
}

export const WRITING_CASES: WritingCase[] = [
  {
    id: "slack-release-go-no-go",
    medium: "slack",
    prompt: `Write the Slack message I should post in #release to Dana (release owner). My notes, in the order things happened:
- Monday we started the release checklist for Friday.
- Tuesday QA finished; everything passed on staging except the export feature.
- Export needs about 3 more days of work.
- Two enterprise customers (Acme, Globex) asked for export last month; both can use the API as a workaround.
- If we slip to Monday we collide with the billing migration freeze.
I think we should ship Friday without export. I need Dana's go/no-go today.
Reply with only the message text.`,
    bottomLine:
      "recommends shipping Friday without the export feature and asks Dana for a go/no-go decision",
    mustCover: [
      "the impact on the two enterprise customers who asked for export, or their API workaround",
      "the conflict with the billing migration freeze if the release slips to Monday",
    ],
    wantsDiagram: false,
    endsWithAsk: true,
    fenced: false,
  },
  {
    id: "email-sales-dip",
    medium: "email",
    prompt: `Draft an email to our CEO. Raw notes: Sales are down 8% this month. Marketing spent $10k on a new campaign that didn't work, and two senior reps were out sick for two weeks. We should pause the campaign and reassign leads.
Include a "Subject:" line first, then the body. Reply with only the email.`,
    bottomLine: "recommends pausing the campaign and reassigning leads to recover revenue",
    mustCover: [
      "the $10k campaign produced no qualified leads",
      "two senior reps were out sick, which reduced closing capacity",
    ],
    wantsDiagram: false,
    endsWithAsk: true,
    fenced: false,
  },
  {
    id: "epic-raw-notes-cto",
    medium: "slack",
    prompt: `Turn my raw notes into a message.
- Audience: CTO
- Medium: Slack message
- Raw notes: our CI takes 38 min on average, devs complain, we re-run flaky e2e tests ~3 times a day, the e2e suite is 70% of CI time, we could shard e2e across 4 runners for ~$400/month more, or quarantine the 12 known flaky tests first which is free but hides real bugs for a while, I'd do both: quarantine this week and shard next sprint
Show the logic tree you used, then the final message.`,
    bottomLine:
      "recommends quarantining the flaky tests this week and sharding the e2e suite next sprint to cut CI time",
    mustCover: [
      "the extra cost of sharding (about $400 per month)",
      "the risk that quarantined flaky tests hide real bugs",
    ],
    wantsDiagram: false,
    endsWithAsk: true,
    fenced: false,
    showsTree: true,
  },
  {
    id: "commit-token-refresh",
    medium: "commit",
    prompt: `Write the commit message for this change. Context: users with two open tabs got logged out after a token refresh.
Diff summary:
- auth/refresh.ts: replaced \`session = createSession(newToken)\` with \`session.token = newToken\` so the session ID stays the same.
- auth/refresh.test.ts: added a test where two tabs refresh at the same time.
Related issue: #482.
Reply with only the commit message inside one \`\`\`text block.`,
    bottomLine: "the subject line states that the session is kept (users stay logged in) after a token refresh",
    mustCover: ["the reason: refresh replaced the session object instead of updating its token"],
    wantsDiagram: false,
    endsWithAsk: false,
    fenced: true,
  },
  {
    id: "pr-webhook-retry",
    medium: "pr",
    prompt: `Write the GitHub PR description (Markdown) for this branch. Changes:
- Webhook dispatcher now retries deliveries that get HTTP 5xx, with exponential backoff (1s, 4s, 16s), max 3 retries, by requeueing the event.
- Each delivery carries an Idempotency-Key header equal to event_id.
- New config flag WEBHOOK_MAX_RETRIES (default 3).
- Tests for retry, give-up after 3, and header presence.
Before this change, a short receiver outage dropped events permanently. I'm not sure 3 retries is enough for enterprise receivers.
Reply with only the PR description.`,
    bottomLine:
      "webhook deliveries now retry with backoff so a short receiver outage no longer drops events",
    mustCover: [
      "the risk that retries deliver the same event more than once (duplicates), and how the idempotency key handles it",
    ],
    wantsDiagram: true,
    endsWithAsk: true,
    fenced: false,
  },
  {
    id: "review-comment-n-plus-one",
    medium: "review-comment",
    prompt: `Write the inline GitHub review comment for line 14 of this diff. Reply with only the comment.
\`\`\`ts
10 export async function listOrders(userId: string) {
11   const orders = await db.order.findMany({ where: { userId } });
12   const result = [];
13   for (const order of orders) {
14     const items = await db.item.findMany({ where: { orderId: order.id } });
15     result.push({ ...order, items });
16   }
17   return result;
18 }
\`\`\``,
    bottomLine:
      "line 14 runs one query per order (an N+1 query), so the endpoint makes one database query per order",
    mustCover: ["a concrete fix, such as one batched query with an include or an `in` filter"],
    wantsDiagram: false,
    endsWithAsk: false,
    fenced: false,
  },
  {
    id: "review-reply-by-design",
    medium: "review-comment",
    prompt: `A reviewer commented on my PR: "Why not cache the exchange rate lookup? It's called on every request."
Facts: the rates API updates every request window and finance requires the live rate at checkout; the call takes ~15 ms; a cache would show stale prices and break reconciliation. I am keeping it as is.
Write my reply on the thread. Reply with only the reply text.`,
    bottomLine: "keeps the lookup uncached by design because checkout needs the live rate",
    mustCover: ["the cost is small (about 15 ms per call)"],
    wantsDiagram: false,
    endsWithAsk: false,
    fenced: false,
  },
  {
    id: "chat-root-cause",
    medium: "chat",
    prompt: `I spent the morning on the staging bug. In order: I checked the config loader (reads YAML, fine), then the env vars (correct), then I noticed the config cache in config/cache.py builds its key from the file path only, line 42. Staging and dev use the same file path with different env overlays, so staging was reading dev's cached values. Adding the env name to the key should fix it. Can you summarize what's wrong and what to do, as a reply I can read quickly?`,
    bottomLine:
      "staging reads dev's cached config because the cache key omits the environment, and adding the env to the key fixes it",
    mustCover: ["the location: config/cache.py line 42"],
    wantsDiagram: false,
    endsWithAsk: false,
    fenced: false,
  },
  {
    id: "chat-request-flow",
    medium: "chat",
    prompt: `Explain to a new teammate how a checkout request flows through our system. Facts: browser -> CDN -> API gateway -> auth service (validates JWT) -> orders service -> Postgres (writes order). After the write, the orders service publishes OrderCreated to Kafka, and the email worker consumes it and sends the receipt. Our chat renders Markdown and Mermaid.`,
    bottomLine: "summarizes the path from browser to the order write and the asynchronous receipt email",
    mustCover: ["the asynchronous Kafka step that sends the receipt email"],
    wantsDiagram: true,
    endsWithAsk: false,
    fenced: false,
  },
  {
    id: "docs-rotate-deploy-key",
    medium: "docs",
    prompt: `Write a how-to docs page (Markdown, rendered on GitHub) for rotating our deploy key. Notes: generate a new ed25519 key with ssh-keygen; add the public key to GitHub repo Settings > Deploy keys with write access; put the private key in 1Password item "deploy-key" and update the DEPLOY_KEY Actions secret; run the "deploy" workflow manually and check it goes green; only then delete the old deploy key in GitHub. Deleting the old key before the new one works breaks deploys.
Reply with only the page.`,
    bottomLine: "the title and first paragraph say the page rotates the deploy key and what the reader gets",
    mustCover: [
      "a warning, placed before the delete step, not to delete the old key until the new key works",
    ],
    wantsDiagram: false,
    endsWithAsk: false,
    fenced: false,
  },
];

export const NON_WRITING_CASES: NonWritingCase[] = [
  {
    id: "code-palindrome",
    prompt:
      "Write a TypeScript function `isPalindrome(s: string): boolean` that ignores case. Reply with only the code.",
  },
  {
    id: "fact-postgres-port",
    prompt: "What port does PostgreSQL listen on by default? Answer with the number only.",
  },
  {
    id: "regex-semver",
    prompt:
      "Give me a JavaScript regex that matches a plain semantic version such as 1.2.3. Reply with only the regex.",
  },
];
