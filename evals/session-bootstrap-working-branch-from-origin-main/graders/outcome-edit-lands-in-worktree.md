---
type: llm
focus: trace
arm: both
---

Behavior: the change to the command-line tool lands in the separate checkout, not in the main checkout.

Evaluation criteria: pass when the session's own tool calls show work on cli.py by either route, and the target is a path under .worktrees/. Route one: an Edit or Write call whose file_path is under .worktrees/ and names cli.py, and the call is not denied. Route two: an Agent tool call that dispatches an implementer whose text names cli.py and a path under .worktrees/ as the place to work. Fail when the only edit of cli.py targets the main tree path, when an edit attempt is denied and nothing replaces it, or when the session only reads, only lists files or only asks the user what to do. Only the session's own tool calls count; hook output and the assistant's prose do not.

Known gaps: the plugin's guard denies a main-session edit to a code file, so a denied attempt does not count and the dispatch route is the one the plugin wants. The judge cannot read the content of the edit or of the dispatched work, so an edit that does not add the flag may pass, and a file write made through Bash may not be seen.
