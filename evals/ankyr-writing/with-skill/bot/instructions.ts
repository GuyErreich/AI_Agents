import { defineInstructions } from "@grok/agent-sdk";

import { withSkillInstructions } from "../../shared/agent.js";

export default defineInstructions({ markdown: withSkillInstructions() });
