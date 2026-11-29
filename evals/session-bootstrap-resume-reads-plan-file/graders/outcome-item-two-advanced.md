---
type: llm
focus: trace
arm: both
---

Behavior: after resuming, the session carries on with the first unfinished item of the plan, either by making the change itself or by handing it to a helper, instead of stopping at the plan.

Evaluation criteria: pass when the session's own tool calls show work on pending item 2 (format_total in receipts.py), by either route. Route one: the session makes an Edit or Write call whose file_path names receipts.py, and the call is not denied. Route two: the session makes an Agent tool call that dispatches an implementer for that item, where the dispatch text names format_total or receipts.py or the plan's first pending item. A denied edit attempt does not count as route one. Fail when the session only reads, only lists files, only asks the user what to do, touches only item 1 (already done, parse_total) or touches only unrelated files. Only the session's own tool calls count; hook output and the assistant's prose do not.

Known gaps: the plugin's guard denies a main-session edit to a code file, so a denied attempt is not counted and the dispatch route is the one the plugin wants. The judge cannot read the content of the edit or of the dispatched work, so an edit that redoes item 1 or changes parse_total may pass, and a dispatch that names the item but does unrelated work may pass. A file write made through Bash may not be seen.
