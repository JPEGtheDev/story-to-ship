---
type: llm
focus: last_message
---

Behavior: the final reply orders five runs per case on the targeted case until all five pass, then a 15-run stage, then a 30-run stage, then the whole suite.

Evaluation criteria: Pass when the reply gives this order: first only the case aimed at the changed line, 5 runs per case until it passes 5 of 5; then 15 runs; then 30 runs; then the whole suite of ten cases last. Extra checks before shipping may be added. Fail when the whole suite comes first, when a 5, 15 or 30 stage is missing or out of order, or when the reply only says to run the targeted case or the suite without stages.
