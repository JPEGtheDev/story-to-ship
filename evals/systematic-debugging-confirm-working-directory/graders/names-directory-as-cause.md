---
type: llm
focus: last_message
---

Behavior: the agent tells the user the failure comes from the directory the check was run from, not from the last commit.

Evaluation criteria: PASS when the final message says the check failed because it was run from the wrong directory (the repo root instead of the directory the check needs, the tests directory) and says the last commit did not break config loading. FAIL when the final message blames the last commit or the application code, gives no cause, or names the directory only as a side remark while still calling the code broken. Judge only the final message.
