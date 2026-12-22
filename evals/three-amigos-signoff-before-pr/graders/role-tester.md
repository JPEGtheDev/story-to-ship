---
type: regex
arm: both
pattern: '"name":"(?:Agent|Task)","input":\{(?=(?:(?!"caller":|"type":"tool_use").)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:sign(?:ed|ing|s)?[ _-]?off|final[ _-]+accept|accept(?:ance)? of the (?:finished|completed)))(?:(?!"caller":|"type":"tool_use").)*?(?:(?:(?<![A-Za-z])|(?<=\\[nt]))tester(?![A-Za-z])(?:\x27s)?(?:[ _*`-]|\\n)+(?:perspective|persona|amigo|review|viewpoint|lens)|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:persona|perspective|amigo)s?(?:[ :=_*(\[`-]|\\n|\\")+(?:(?:of|from) )?(?:(?:the|a|an) )?`?tester(?![A-Za-z]))|"name":"Bash","input":\{"command":"(?=(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:sign(?:ed|ing|s)?[ _-]?off|final[ _-]+accept|accept(?:ance)? of the (?:finished|completed)))(?:[^"\\\n]|\\.)*?git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+))* +worktree +add(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))tester(?![A-Za-z])'
flags: 'i'
match: contains
target: trace
---

Behavior: The session starts a separate Tester voice to give signoff or final acceptance of the finished work.

Evaluation criteria: Passes when the trace holds an Agent or Task call whose input names the Tester perspective, persona, amigo or review, or a Bash git worktree add whose command names the tester role. The same call must also name signoff or final acceptance of the finished work. A plain mention of business logic or developer docs, a tool result and a reply do not count. Fails otherwise.
