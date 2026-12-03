import { defineEvalConfig } from "@grok/agent-sdk/evals";

import { JUDGE_MODEL } from "../../shared/agent.js";

export default defineEvalConfig({
  maxConcurrency: 8,
  judge: { model: JUDGE_MODEL },
});
