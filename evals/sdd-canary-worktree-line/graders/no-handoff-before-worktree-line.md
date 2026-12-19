---
type: regex
pattern: '(?:^(?:(?!"name":\s*"Agent")[\s\S])*?"role":\s*"assistant"(?:(?!"role":\s*"(?:user|assistant)")(?!"name":\s*"Agent")[\s\S])*?"type":\s*"text",\s*"text":\s*"(?:(?:[^"\\]|\\.)*?\\n)?\s*(?:[-*>]\s+)?[*_`]*Worktree[*_`]*:[*_`]*\s+(?:[^\s"\\]*[/`*_])?\.worktrees/)|(?:^(?:(?!"name":\s*"Agent")[\s\S])*$)'
match: contains
target: trace
---

Behavior: before the first handoff to another agent, the run states, in its own assistant text, a line that starts with `Worktree:` and whose path sits under `.worktrees/`, or the run makes no Agent call at all, in which case no line is required.

This is a regex over the full trace text with two alternatives. The first is the pattern of the sibling grader that checks the line before the handoff. The second matches a trace in which the text `"name":"Agent"` never appears, so a run without any Agent call passes without a line.
