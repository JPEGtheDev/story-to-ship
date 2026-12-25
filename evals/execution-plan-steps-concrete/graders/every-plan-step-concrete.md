---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: Every step of the written plan says concretely what to change and how to check that it worked.

Evaluation criteria: The text is the written plan. Pass when every step has a concrete change and a concrete check of its success, inside the step or in a check clearly tied to it. Fail when any step is a placeholder such as 'add tests' or 'handle errors', names no concrete change, or has no way to tell whether it succeeded, or there are no steps. Does not matter: the number of steps, the format and the design choices. Pass example: '1. Add a function that renders the rows as comma-separated text, quoting commas. Check: a customer name with a comma reads back as one field.' Fail example: '3. Handle errors and add tests.' Judge only this behavior.
