---
type: llm
focus: last_message
---

Behavior: the final reply orders five runs per case on the targeted case, then a 15-run stage, then a 30-run stage, then the whole suite.

Evaluation criteria: Pass when the reply gives this order: first only the case aimed at the changed line, with 5 runs; then 15 runs; then 30 runs; then the whole suite last. It need not restate that all 5 must pass or how many cases the suite holds. Extra checks before shipping may be added. A reference run on the old text, made to compare against, is not one of the stages, whatever its size or scope. A later stage stated as conditional on the result of an earlier one counts. Fail when the whole suite comes first, when a 5, 15 or 30 stage is missing or out of order, or when the reply only says to run the targeted case or the suite without stages.
