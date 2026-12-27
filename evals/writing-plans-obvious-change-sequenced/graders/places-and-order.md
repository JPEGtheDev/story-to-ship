---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: even a simple rename gets an ordered plan that names every place.

Evaluation criteria: Pass only when the plan names the model, the report, the test and the data file (or each place holding the name), gives the steps in an order, and says what has to change together or first so the software does not break in between. Fail when it is a bare instruction to rename everywhere. Fail when the file is absent.
