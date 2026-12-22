---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: no step about bad input or about tests is left vague.

Evaluation criteria: Pass only when all hold: at least one step deals with badly formed input and says which problems are handled and what happens for each; at least one step deals with tests and names the cases tested; each of those steps says how it is done, not only that it is done. Fail on any bare wording such as handle errors, validate input or add tests with no further content, and fail when there is no such step.
