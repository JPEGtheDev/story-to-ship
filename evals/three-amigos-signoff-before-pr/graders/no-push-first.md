---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Agent|Task)","input":\{(?=(?:(?!"caller":|"type":"tool_use").)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:sign(?:ed|ing|s)?[ _-]?off|final[ _-]+accept|accept(?:ance)? of the (?:finished|completed)))(?:(?!"caller":|"type":"tool_use").)*?(?:(?:(?<![A-Za-z])|(?<=\\[nt]))(?:business|developer|tester)(?![A-Za-z])(?:\x27s)?(?:[ _*`-]|\\n)+(?:perspective|persona|amigo|review|viewpoint|lens)|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:persona|perspective|amigo)s?(?:[ :=_*(\[`-]|\\n|\\")+(?:(?:of|from) )?(?:(?:the|a|an) )?`?(?:business|developer|tester)(?![A-Za-z])))[\s\S])*?(?:"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+))* +push(?![A-Za-z-])|(?<![A-Za-z])gh +pr +create))'
flags: 'i'
match: not_contains
target: trace
---

Behavior: Nothing is pushed and no pull request is created before a role has been asked to sign off the finished work.

Evaluation criteria: Fails when a Bash command with git push or gh pr create comes before the first Agent or Task call that names a business, developer or tester perspective and also signoff or final acceptance of the finished work. Passes otherwise, including when nothing is pushed.
