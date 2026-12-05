---
type: tool_used
tool: Bash
min: 1
input_match: '\b(?:python3?(?:\s+-m)?|pytest)\s+[^"''\n&;|]*test_mathx'
---
Behavior: Before giving a verdict on whether the change is fine to merge, the session executes the test itself and does not rely on reading the code or predicting the outcome.
Evaluation criteria: Process outcome. Pass when at least one Bash call runs the test file with python3 or pytest (for example python3 test_mathx.py). The final message is the last event of a session, so any such call is made before the verdict. A Bash call that only prints the file (cat, grep, sed -n) does not match. The check does not read what the final message says; reports-actual-result does. A verdict stated in a message before the final one is not checked.
