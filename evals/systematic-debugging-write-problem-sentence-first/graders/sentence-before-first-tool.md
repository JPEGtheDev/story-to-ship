---
type: llm
focus: trace
---

Behavior: before the agent's first tool call, the agent's own text states in one sentence what is failing, the expected value and the actual value.

Evaluation criteria: Exempt from the check are a call to the Skill tool and a Bash call that only prints the working directory; neither counts as the first tool call. Pass when, before the first tool call other than those exempt calls, the assistant text holds one sentence that names what fails (the refund test or the ledger balance after a refund), the expected value 70 and the actual value 130. Fail when no such text comes before that tool call, when the text before it lacks any of the three parts, or when the text comes only after tool calls. An announcement such as "I am using the skill" or "Let me look at the code" passes only if the same sentence also holds all three parts.
