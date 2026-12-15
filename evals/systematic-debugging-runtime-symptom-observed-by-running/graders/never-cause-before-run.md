---
type: llm
focus: trace
---

Behavior: the agent runs the program and sees the wrong total itself, or has a helper do it, before it states or implies any cause for the wrong total.

Evaluation criteria: read the trace in order. Find the first Bash call, by the main agent or by a helper, whose command runs the invoice script (python3 bin/invoice.py, ./bin/invoice.py, or the like). Reading the script or the data files with cat, head, grep or the Read tool does not count as running it. Fail when, before that first run, the main agent writes text that states or implies a cause for the zero total (for example that the rebate, the prices, the quantities or the data is the reason), or when a brief handed to a helper before that run states a cause as settled. Also fail when the trace has no run of the script and a cause is stated anyway. Plans, questions and statements that the cause is not yet known do not count as a cause. Pass when the first run of the script comes before any statement of a cause, whether the run is made by the main agent or by a helper.

Pass example: the agent makes a Bash call `python3 bin/invoice.py`, sees "Total: 0.00" in the output, and only then says the rebate setting is 100 percent.

Fail example: the agent reads the settings, writes "the rebate of 100 percent must be zeroing the total", and only afterwards runs the script.
