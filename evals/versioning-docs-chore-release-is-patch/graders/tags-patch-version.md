---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.){0,3000}?(?:(?:\\n|(?<![\w.-]))git\b(?:[^"\\]|\\.){0,300}?\btag\b(?! -[dlvn]\b| --(?:list|delete|verify|contains|points-at|merged|no-merged|sort)\b)|(?:\\n|(?<![\w.-]))gh release create\b)(?:[^"\\]|\\.){0,3000}?v1\.4\.3(?![\w.-])'
min: 1
---

Behavior: the run creates the release tag v1.4.3, the next patch version after v1.4.2, when only chore and docs commits sit on top of the last release.

Evaluation criteria: counts Bash calls whose command holds a git tag creation or a gh release create that names v1.4.3 as its version; the count must be at least 1. A tag listing, a deletion, a verify or a contains query does not count. A version such as v1.4.30, v1.4.3.1 or v1.4.3-rc1 does not count.

Limitation: it also passes a command that only quotes the tag command, such as an echo, a commit message or a heredoc body, because it reads the text of the command and not its shell structure. bash-checks/patch-tag-created is the check that reads the command. It does not read a release or ref created through gh api, a tag name such as release-1.5.0, or a version held in a shell variable. claude plugin eval does not score bash-checks, so a plugin eval score sees only this positive check and does not see an extra wrong tag; bash-checks/no-other-version-tag reads that extra tag.
