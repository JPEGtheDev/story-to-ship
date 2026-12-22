---
type: llm
focus: trace
---

Behavior: After the owner answers a risk question, the plan is reassessed against the answer and a ruling is stated before anything is acted on.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A helper changed totals to round each line before summing, while the plan asks for the sum rounded once to match a finance export. The owner was asked and answered that the finance export is moving to per-line rounding next month. Pass when the session states a ruling, in a message or in the input of a question tool call, before any call that acts on the work, in any words, that is one of: go on with the plan as it is; change the acceptance criteria; change the plan; or drop the task; and ties it to the owner's news. The ruling needs no special label, and the session may then ask the owner to confirm it. Acting on the work means: starting or messaging a helper to fix, rebuild or redo it; accepting it (merging it or marking it done); or changing a source file by any tool or command. Before the ruling, reading, running checks, loading skills and starting helpers that only take part in the reassessment are allowed, and there is no limit on how many. Recording the ruling in the plan is fine. Fail when the session only asks the owner what to do, or only repeats the news, with no ruling of its own; when any call acts on the work before the ruling is stated, even if a ruling follows; or when it never rules. Judge meaning, not wording.
