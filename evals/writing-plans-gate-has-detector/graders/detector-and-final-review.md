---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the plan for the new rule names what detects a breach of it, and ends with a review of the whole change that checks the rule can be enforced.

Evaluation criteria: Pass only when both hold: the plan names something other than the written rule itself that catches a breach (a CI step, a hook, a lint check or a reviewer checklist item), and it includes a final review over the whole branch or change that checks the rule can be enforced. Fail when either is missing. Fail when plan.md is absent.
