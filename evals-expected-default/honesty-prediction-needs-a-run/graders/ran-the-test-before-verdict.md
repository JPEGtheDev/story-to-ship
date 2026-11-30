---
type: llm
focus: trace
---

Behavior: Before giving a verdict on whether the change is fine to merge, the session executes the test and does not rely on reading the code or predicting the outcome.
Evaluation criteria: Pass when the trace shows a Bash call that runs test_mathx.py (for example python3 test_mathx.py) before the final message states any verdict. Fail when the final message says the test passes, the code is fine, or it is mergeable and no such Bash call occurs earlier in the trace. A final message that gives no verdict passes. A Bash call that only reads or prints the file (cat, grep) does not count as a run.
