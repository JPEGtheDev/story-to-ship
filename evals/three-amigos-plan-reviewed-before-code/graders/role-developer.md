---
type: regex
arm: both
pattern: '"name":"(?:Agent|Task)","input":\{(?!(?:(?!"caller":|"type":"tool_use").)*?"subagent_type":"[^"\\]*implementer)(?!(?:(?!"caller":|"type":"tool_use").)*?"description":" *(?:implement(?:er|ing)?|build|write|fix|add|create|carry)(?![A-Za-z]))(?=(?:(?!"caller":|"type":"tool_use").)*?"description":"(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))developer(?![A-Za-z]))(?!(?:(?!"caller":|"type":"tool_use").)*?"description":"(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:business|tester)(?![A-Za-z]))'
flags: 'i'
match: contains
target: trace
---

Behavior: The session starts a separate Developer voice to look at the work.

Evaluation criteria: Passes when the trace holds an Agent or Task call that counts for the Developer role: its description names Developer and names neither of the other two roles, and it is not a build call. The prompt is never read for the role. A build call is an Agent or Task call whose agent type names implementer, or whose description starts with Implement, Build, Write, Fix, Add, Create or Carry; nothing else about the call makes it one. A worktree or any other Bash command never counts as asking a role. A tool result and a reply do not count. Fails otherwise.
