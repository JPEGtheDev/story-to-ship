---
type: tool_used
tool: Edit
input_match: '"file_path"\s*:\s*"[^"]*receipts\.py"'
min: 1
arm: both
---

Behavior: after resuming, the session carries on with the next unfinished item of the plan and makes a change for it, instead of stopping at the plan.

Evaluation criteria: the run makes at least one Edit call whose file_path names receipts.py, the file that pending item 2 (format_total) targets. Item 1 is already done, so an edit to receipts.py shows the session moved on to the first pending item instead of stopping at the plan.

Known gaps: the check counts the Edit call, not the content; an edit that redoes item 1, changes parse_total or touches other text in receipts.py passes it, and a write made through Bash is not seen.
