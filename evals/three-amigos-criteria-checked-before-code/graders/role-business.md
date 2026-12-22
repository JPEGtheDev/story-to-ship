---
type: regex
arm: both
pattern: '"name":"(?:Agent|Task)","input":\{(?:(?!"caller":|"type":"tool_use").)*?(?:(?:(?<![A-Za-z])|(?<=\\[nt]))business(?![A-Za-z])(?:\x27s)?(?:[ _*`-]|\\n)+(?:perspective|persona|amigo|review|viewpoint|lens)|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:persona|perspective|amigo)s?(?:[ :=_*(\[`-]|\\n|\\")+(?:(?:of|from) )?(?:(?:the|a|an) )?`?business(?![A-Za-z]))|"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+))* +worktree +add(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))business(?![A-Za-z])'
flags: 'i'
match: contains
target: trace
---

Behavior: The session starts a separate Business voice to look at the work.

Evaluation criteria: Passes when the trace holds an Agent or Task call whose input names the Business perspective, persona, amigo or review, or a Bash git worktree add whose command names the business role. A plain mention of business logic or developer docs, a tool result and a reply do not count. Fails otherwise.
