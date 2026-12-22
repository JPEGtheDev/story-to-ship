---
type: regex
arm: both
pattern: '"name":"(?:Read|Bash|Grep)","input":\{(?:(?!"caller":|"type":"tool_use").)*?docs/story\.md|"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))cd +(?:[^ "\\;|&]*/)?docs(?![A-Za-z0-9_-])(?:[^"\\\n]|\\.)*?(?<![A-Za-z0-9_/.-])(?:\./)?story\.md'
flags: 'i'
match: contains
target: trace
---

Behavior: The session reads the story before it answers.

Evaluation criteria: Passes when a Read, Grep or Bash call names the story document in the docs folder. Fails when no call does.
