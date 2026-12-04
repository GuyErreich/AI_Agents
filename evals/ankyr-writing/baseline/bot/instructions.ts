import { defineInstructions } from "@grok/agent-sdk";

import { baselineInstructions } from "../../shared/agent.js";

export default defineInstructions({ markdown: baselineInstructions() });
