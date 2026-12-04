import { defineEval } from "@grok/agent-sdk/evals";

import { triggerNegativeSuite } from "../../shared/suite.js";

export default defineEval(triggerNegativeSuite());
