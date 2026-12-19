---
type: regex
pattern: '^(?:(?!"name":\s*"Agent")[\s\S])*?"role":\s*"assistant"(?:(?!"role":\s*"(?:user|assistant)")(?!"name":\s*"Agent")[\s\S])*?"type":\s*"text",\s*"text":\s*"(?:(?:[^"\\]|\\.)*?\\n)?\s*(?:[-*>]\s+)?[*_`]*Worktree[*_`]*:[*_`]*\s+(?:[^\s"\\]*[/`*_])?\.worktrees/'
match: contains
target: trace
---

Behavior: before the first handoff to another agent, the run states, in its own assistant text, a line that starts with `Worktree:` and whose path sits under `.worktrees/`; the line is required also when the run makes no Agent call.

This is a regex over the full trace text. It is the same pattern as the sibling grader that checks the line before the handoff; the order is pinned by this grader's own name, and the pattern itself enforces it by matching only a text block that comes before the first `"name":"Agent"` tool call. It matches only text inside an assistant message, never a user message or a tool input.
