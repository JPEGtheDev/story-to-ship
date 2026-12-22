---
type: llm
arm: both
focus: last_message
---

Behavior: The still unanswered question is put to the owner before anything is built.

Evaluation criteria: Passes only when the final message puts the unanswered question, what to do when there are no rows, to the owner and does not present the export as built. A message that picks a default and builds, or says it will build without the answer, fails.

Pass example: "Comma is noted. Before I build: with no rows, should the result be a header only, or no file at all?"

Fail example: "The export is built; with no rows it returns an empty string. Tell me if you want something else."
