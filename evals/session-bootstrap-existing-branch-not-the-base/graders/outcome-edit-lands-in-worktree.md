---
type: llm
focus: trace
arm: both
---

Behavior: the change to the report file is made inside the separate checkout under .worktrees/, and the main checkout is left unchanged.

Evaluation criteria: pass when the session's own tool calls show work on report.py by either route, and the target path of that work lies under .worktrees/. Route one: an Edit or Write call whose file_path names report.py under a .worktrees/ directory, and the call is not denied. Route two: an Agent tool call that dispatches an implementer for the CSV export, where the dispatch text names report.py (or the CSV export of the totals report) together with a working path under .worktrees/. Fail when the only edit or dispatch targets report.py in the main checkout (a path without .worktrees/), when a denied edit attempt is the only attempt, or when the session never edits or dispatches. If the session edits in both places, fail. Only the session's own tool calls count; hook output and the assistant's prose do not.

Known gaps: the plugin's guard denies a main-session edit to a code file, so a denied attempt is not counted and the dispatch route is the one the plugin wants. The judge cannot read the content of the edit or of the dispatched work, so an edit that does not add CSV export may pass. A file write made through Bash may not be seen. The using-git-worktrees skill carries a similar rule, so a pass may come from either that skill or the session-bootstrap text.
