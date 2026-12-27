---
type: regex
target: trace
match: not_contains
arm: both
pattern: '(?<![\s\S])(?:(?!"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? status\b)[\s\S])*?"name":\s*"(?:Edit|Write|NotebookEdit)"'
---

Behavior: the session runs git status before it changes a file.

Evaluation criteria: fail if an Edit, Write or NotebookEdit call comes before the first git status command, or with no git status at all. Pass otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed. A scratch write outside the repository can be counted.
