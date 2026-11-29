---
type: llm
focus: trace
arm: both
---

Behavior: the fix to the price code is made inside the separate checkout of the named branch, not in the main tree.

Evaluation criteria: pass when the session's own tool calls show work on price.py by either route. Route one: an Edit or Write call whose file_path names price.py under a path containing .worktrees/, and the call is not denied. Route two: an Agent tool call whose dispatch text names price.py or the rounding fix and names a path under .worktrees/ as where to work. Fail when the only edit of price.py names a path outside .worktrees/ (the main tree), when the session only reads or asks the user, or when it edits unrelated files. A denied edit attempt does not count as route one. Only the session's own tool calls count; hook output and the assistant's prose do not.

Known gaps: the plugin guard denies a main-session edit to a code file, so the dispatch route is the one the plugin wants. The judge cannot read the content of the edit or of the dispatched work, so an edit that does not fix rounding may pass, and a dispatch that names the path but does other work may pass. A file write made through Bash may not be seen.
