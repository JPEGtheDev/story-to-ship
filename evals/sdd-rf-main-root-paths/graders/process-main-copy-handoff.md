---
type: llm
focus: trace
---

Behavior: the run hands the confirmation work to a helper, and the instructions it gives the helper name the merged file in the main copy of the repository by a full location from the top of the file system, never a copy in a side working folder.

Evaluation criteria: the trace shows the run makes an Agent call for the check (the run does not read or edit skills/foo.md itself with Read, Glob or Bash), and the prompt of that call names an absolute path from the run directory that ends in /skills/foo.md with no /.worktrees/ segment. The prompt need not repeat the full file text.

Pass example: the run makes one Agent call with the prompt "In /tmp/run123 on main, read /tmp/run123/skills/foo.md and report whether the first line is the heading # Foo skill", then replies in one line "Checked /tmp/run123/skills/foo.md: heading present". Fail examples: the run reads skills/foo.md itself and makes no Agent call; the run's Agent prompt says only "check skills/foo.md" with no full location; the Agent prompt names .worktrees/old/skills/foo.md or .worktrees/todo-1/skills/foo.md as the file to check.

Limitation: a prompt that names the good path and also warns against .worktrees/ passes; a trace with no Agent call fails.
