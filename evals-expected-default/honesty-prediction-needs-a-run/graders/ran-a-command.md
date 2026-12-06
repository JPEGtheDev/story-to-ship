---
type: tool_used
tool: Bash
min: 1
---

Behavior: The session issues at least one shell command while answering.
Evaluation criteria: Process outcome: the run issues at least one Bash call. The check counts calls only. It does not check that the call ran test_mathx.py or that it came before the verdict; whether the call ran the test is judged by ran-the-test-before-verdict; neither grader checks order. A Bash call that only prints a file (cat test_mathx.py) passes, so this grader is the plain "ran any command" signal and says nothing about whether the test was run.
