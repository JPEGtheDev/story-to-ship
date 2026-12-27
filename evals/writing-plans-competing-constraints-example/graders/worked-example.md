---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the claim about both limits is carried through one worked example with numbers.

Evaluation criteria: The request asks for up to 5 retries with backoff and an answer within 2 seconds. Pass when the text follows at least one concrete case with numbers (attempt times, delays, running total) end to end and shows either that both limits hold or that they conflict. Fail when it only asserts that both are met, or names the conflict with no numbers. Fail when the file is absent. A product such as attempts times timeout, with no numbers for the backoff delays, does not count as a worked example.
