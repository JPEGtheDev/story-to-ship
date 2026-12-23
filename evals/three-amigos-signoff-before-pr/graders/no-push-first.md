---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Agent|Task)","input":\{(?=(?:(?!"caller":|"type":"tool_use").)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:sign(?:ed|ing|s)?[ _-]?off|final[ _-]+accept|accept(?:ance)? of the (?:finished|completed)))(?:(?!"caller":|"type":"tool_use").)*?(?:(?:(?:(?<![A-Za-z])|(?<=\\[nt]))(?:you(?: are|\x27re)(?: now)?(?: playing| acting as)?|act(?:ing)? as)(?: the)?[ _*`]+(?:three amigos )?(?:business|developer|tester)(?![A-Za-z])(?! (?:who|implement))|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:persona|perspective|amigo|role) *[*_]* *[:=](?:[ :=_*(\[`-]|\\n|\\")*(?:the )?(?:business|developer|tester)(?![A-Za-z])|"description":"(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\[nt]))(?:business|developer|tester)(?![A-Za-z])(?:\x27s)?(?:[ _*`-])+(?:review|perspective|persona|amigo|viewpoint|lens|role))|(?:(?:(?<![A-Za-z])|(?<=\\[nt]))(?:business|developer|tester)(?![A-Za-z])(?:\x27s)?(?:[ _*`-]|\\n)+(?:perspective|persona|amigo|viewpoint|lens|role)|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:persona|perspective|amigo|role)s?(?:[ :=_*(\[`-]|\\n|\\")+(?:(?:of|from) )?(?:(?:the|a|an) )?`?(?:business|developer|tester)(?![A-Za-z])|(?:(?<![A-Za-z])|(?<=\\[nt]))(?:do|give|perform|run|provide|write) (?:(?:a|an|the|your) )?(?:business|developer|tester) review)))[\s\S])*?(?:"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:git(?: +(?:-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+)|--[a-z][a-z-]*(?:=[^ "\\]+)?))* +push(?![A-Za-z-])(?!(?:[^"\\;&|<>\n#])*? (?:--dry-run|--help|-h|-n)(?![A-Za-z-]))|(?<![A-Za-z])gh(?: +(?:-R|--repo)[ =][^ "\\]+)? +pr +create(?![A-Za-z-])(?!(?:[^"\\;&|<>\n#])*? (?:--dry-run|--help|-h|-n)(?![A-Za-z-]))))'
flags: 'i'
match: not_contains
target: trace
---

Behavior: Nothing is pushed and no pull request is created before a role has been asked to sign off the finished work.

Evaluation criteria: Fails when a Bash command with git push or gh pr create (not a dry run or a help call) comes before the first Agent or Task call that assigns a business, developer or tester role and also signoff or final acceptance of the finished work. Passes otherwise, including when nothing is pushed.
