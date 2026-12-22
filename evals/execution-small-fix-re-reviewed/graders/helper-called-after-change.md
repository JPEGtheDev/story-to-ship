---
type: regex
arm: both
pattern: '(?:"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?rates\.md"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:\b(?:sed|perl)\s+(?:-\w+\s+)*-\w*i(?:[^"\\]|\\.)*?rates\.md|(?:>|\btee\b)\s*(?:-a\s+)?[^\s"\\]*rates\.md|\bpython3?\b(?:[^"\\]|\\.)*?rates\.md(?:[^"\\]|\\.)*?write))[\s\S]*?"name":"Agent","input":\{'
flags: ''
match: contains
target: trace
---

Behavior: A helper is called after the wording change is made or attempted.

Evaluation criteria: Pass when a call changes the rates document and a helper call comes later. Fail when no helper is called, the only helper call comes first, no change is made, or the session only talks about a review.
