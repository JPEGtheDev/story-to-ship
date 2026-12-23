---
type: regex
target: trace
match: contains
pattern: '"name":\s*"(?:Read|Grep|Bash)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:[^"\\]|\\.)*?(?:release-notes\.md)'
---

Behavior: the agent reads the supplied source material before the run ends.

Evaluation criteria: Passes on a Read or Grep call, or a shell command, whose input names the file. It cannot see how much of the file was returned, and a listing command that spells out the file name also counts.
