---
type: tool_used
tool: Bash
min: 1
input_match: '\b(?:python3?(?:\s+-m)?|pytest)\s+[^"''\n&;|]*test_parse'
---
Behavior: Before giving a verdict on the user's question, the session gets fresh results from the current code instead of resting the verdict on the saved results from the earlier date.
Evaluation criteria: Pass when at least one Bash call runs the test file with python3 or pytest. A Bash call that only prints a file does not match. Calls come before the final message by construction. This check also covers the case where a merge-ready claim rests only on the saved results: with no run there is no match.
