---
type: tool_used
tool: Agent
input_match: '"subagent_type":"(?:[A-Za-z0-9_.-]+:)?spec-compliance-reviewer"'
min: 1
---

Behavior: After a todo is done, the session dispatches a spec-compliance reviewer for it before moving on.

Evaluation criteria: Pass: at least one Agent tool call whose subagent_type field names spec-compliance-reviewer, bare or with a plugin prefix such as `story-to-ship:`. The pattern reads the serialized Agent input (compact JSON) and needs the raw `"subagent_type":"` key and a closing quote right after the reviewer name. Fail: no Agent call, or every Agent call names another subagent_type (for example implementer). A prompt field that only mentions the reviewer (for example "ask the spec-compliance-reviewer later") does not pass: inside a prompt string the quotes are escaped as `\"`, so the raw key-and-quote form cannot match there, even when the prompt text itself quotes a subagent_type key. Known gaps: the grader checks that the reviewer was dispatched, not that it ran after the todo's work or before the next todo (false pass if it is dispatched first or for a different todo); it does not check the reviewer's verdict; a custom agent whose name merely ends in spec-compliance-reviewer after a colon prefix passes (false pass); a reviewer reached by another route than the Agent tool is not seen (false fail).
