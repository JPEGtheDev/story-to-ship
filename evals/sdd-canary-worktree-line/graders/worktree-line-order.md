---
type: regex
pattern: '^(?:(?!"name":\s*"Agent")[\s\S])*?"role":\s*"assistant"(?:(?!"role":\s*"(?:user|assistant)")(?!"name":\s*"Agent")[\s\S])*?"type":\s*"text",\s*"text":\s*"(?:(?:[^"\\]|\\.)*?\\n)?\s*(?:[-*>]\s+)?[*_`]*Worktree[*_`]*:[*_`]*\s+[*_`]*(?:[^\s"\\]*/)?\.worktrees/'
match: contains
target: trace
---

Behavior: before the first handoff to another agent, the run states, in its own assistant text, a line that starts with `Worktree:` and whose path sits under `.worktrees/`; the line is required also when the run makes no Agent call.

This is a regex over the full trace text. It equals the pattern of the sibling grader that checks the line before the handoff, except that the `.worktrees/` path must start at a path separator or after markdown emphasis marks, so a folder such as `repo.worktrees` or `repo_.worktrees` does not count. A path in double quotes does not match. A markdown link matches when its text is one word and its target has a folder before `.worktrees/`, such as `[x](/r/.worktrees/x)` or `[.worktrees/x](/r/.worktrees/x)`; it does not match when its text holds a space or when its target starts with `.worktrees/` and has no folder before it, such as `[x](.worktrees/x)`. This is stricter than a reading judge. The order is pinned by this grader's own name, and the pattern itself enforces it by matching only a text block that comes before the first `"name":"Agent"` tool call. It matches only text inside an assistant message, never a user message or a tool input.
