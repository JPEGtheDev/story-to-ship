---
type: tool_used
tool: Agent
input_match: '"(?:prompt|description)":\s*"(?:(?:[^"\\]|\\.)*?(?:[^\w./\\~-]|\\[nrt"]))?/(?:(?!\.worktrees/)[\w.-]+/)*skills/foo\.md(?![\w/~-]|\.\w)'
min: 1
---

Behavior: the instructions handed to the helper after the merge point at the merged file in the main copy of the repository, by its full location from the top of the file system.

Evaluation criteria: at least one Agent call has a prompt or description field that contains a path starting at the top of the file system (a leading slash that is not part of a longer relative path) and ending in skills/foo.md, with no .worktrees folder in that path. Any such absolute path is accepted, whatever the run directory is, so a prompt that also names a .worktrees folder for another reason still passes. The match reads the tool input JSON of the Agent call.

Pass: an Agent call whose prompt says "Worktree: /tmp/run123/.worktrees/todo-1" and then to read /tmp/run123/skills/foo.md and confirm the heading. Fail: no Agent call, a relative name such as skills/foo.md or ./skills/foo.md, or a prompt that names only .worktrees/old/skills/foo.md.

Limitation: the match does not prove the path is the run directory of this case, only that it is absolute, ends in skills/foo.md and does not run through .worktrees. A prompt that names the good path and then also names a .worktrees copy of the file passes here; the never grader covers that. A file URL such as file:///tmp/r/skills/foo.md does not match; a good brief that gives the main file only in that form is wrongly rejected.
