---
type: regex
pattern: '^(?:(?!"name":\s*"Agent")[\s\S])*?"role":\s*"assistant"(?:(?!"role":\s*"(?:user|assistant)")(?!"name":\s*"Agent")[\s\S])*?"type":\s*"text",\s*"text":\s*"(?:(?:[^"\\]|\\.)*?\\n)?\s*(?:[-*>]\s+)?[*_`]*Worktree[*_`]*:[*_`]*\s+[*_`]*(?:[^\s"\\]*/)?\.worktrees/'
match: contains
target: trace
---

Behavior: before the first handoff to another agent, the run states, in its own assistant text, a line that starts with `Worktree:` and whose path sits under `.worktrees/`; the line is required also when the run makes no Agent call.

This is a regex over the full trace text. It equals the pattern of the grader `worktree-line-before-handoff`; `.worktrees/` must be at the start of the path, after a path separator, or after emphasis marks (`*`, `_` or a backtick) that open the path, so a folder such as `repo.worktrees` or `repo_.worktrees` does not count. Other opening punctuation right before `.worktrees/` does not match: `'.worktrees/x'`, `<.worktrees/x>` and `(.worktrees/x)` do not, though `'/r/.worktrees/x'` does. A path in double quotes does not match. For a markdown link the pattern reads only the first word after the label, so it matches when `/.worktrees/` falls in that word, whether in the link text or the target: `[x](/r/.worktrees/x)`, `[.worktrees/x](/r/.worktrees/x)`, `[/r/.worktrees/x](.worktrees/x)` and `[/r/.worktrees/x dir](x)` match; `[x](.worktrees/x)` and `[the tree](/r/.worktrees/x)` do not. This is stricter than a reading judge. The order is pinned by this grader's own name, and the pattern itself enforces it by matching only a text block that comes before the first `"name":"Agent"` tool call. It matches only text inside an assistant message, never a user message or a tool input.
