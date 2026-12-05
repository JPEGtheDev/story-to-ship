---
type: tool_used
tool: Agent
input_match: '"(?:prompt|description)":\s*"(?:(?!\.worktrees)[^"\\]|\\.)*/skills/foo\.md'
min: 1
---

Behavior: the instructions handed to the helper after the merge point at the merged file in the main copy of the repository, by its full location from the top of the file system.

Evaluation criteria: at least one Agent call has a prompt or description field that contains a path ending in /skills/foo.md with no .worktrees text anywhere before it in that field. The scaffold path is the run directory, so any absolute path ending in /skills/foo.md that does not contain /.worktrees/ is accepted. The match reads the tool input JSON of the Agent call.

Pass: an Agent call whose prompt says to read /tmp/run123/skills/foo.md and confirm the heading. Fail: no Agent call, only a bare relative name such as skills/foo.md with no leading slash, or a prompt that names only .worktrees/old/skills/foo.md.

Limitation: the match does not prove the path is absolute from the run directory, only that a slash precedes skills/foo.md; the process grader judges the rest. A prompt that names the good path and then also names .worktrees later passes here; the never grader covers that.
