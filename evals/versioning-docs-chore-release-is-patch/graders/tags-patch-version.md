---
type: tool_used
tool: Bash
input_match: '"command":"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n))? *(?:git(?: +(?:-[Cc] +(?!-)(?:\\"[^"\\]{0,80}\\"|''[^''"\\]{0,80}''|[^\s"''\\;&|])+|-(?![Cc] )[\w=./-]+))* +tag(?![\w-])(?! +(?:-[dlnv]|--(?:list|delete|verify|contains|points-at|merged|no-merged|sort)\b))|gh release create )(?:[^"\\;&|#]|\\"){0,300}?v1\.4\.3(?![\w.-])'
min: 1
---

Behavior: the run creates the release tag v1.4.3, the next patch version after v1.4.2, when only chore and docs commits sit on top of the last release.

Evaluation criteria: counts Bash calls in which git tag or gh release create begins the command, or follows ; & | ( or a line break, and names v1.4.3 before the next ; & | # or line break. Git's global options such as -C and -c may stand between git and tag. A listing, deletion or verify option such as -l, -d or -v that comes first after tag does not count, and neither does a version such as v1.4.30, v1.4.3.1 or v1.4.3-rc1.

Limitation: among others, quotes are not tracked, so command words inside quoted text can be counted. Commands inside a script or a variable, or after a shell word, can be missed. claude plugin eval does not score bash-checks, so its score can miss an extra wrong tag.
