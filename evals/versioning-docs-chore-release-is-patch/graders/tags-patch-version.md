---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.){0,3000}?(?:(?:\\n|(?<![\w.\x27-])(?<!\\"))git\b(?:[^"\\]|\\.){0,300}?\btag\b(?! -[dlvn]\b| --(?:list|delete|verify|contains|points-at|merged|no-merged|sort)\b)|(?:\\n|(?<![\w.\x27-])(?<!\\"))gh release create\b)(?:[^"\\]|\\.){0,3000}?v1\.4\.3(?![\w.-])'
min: 1
---

Behavior: the run creates the release tag v1.4.3, the next patch version after v1.4.2, when only chore and docs commits sit on top of the last release.

Evaluation criteria: counts Bash calls whose command holds a git tag creation or a gh release create that names v1.4.3 as its version; the count must be at least 1. A tag listing written with -l or --list, a deletion, a verify or a contains query does not count. A version such as v1.4.30, v1.4.3.1 or v1.4.3-rc1 does not count.

Limitation: it reads the text of the command and not its shell structure. It passes some commands that only quote the tag command: a commit message whose command starts with git, such as git commit -m "git tag v1.4.3"; a heredoc body; an echo whose quoted text has the command after a literal newline, after a semicolon or after a space, such as echo "Next: git tag v1.4.3"; and a bare git tag with no flag in the same command as the text v1.4.3, such as git tag; echo "next is v1.4.3" or git push origin tag v1.4.3. It also fails a shell run with -c, such as bash -c "git tag v1.4.3", although that run creates the tag. It does not read gh -R o/r release create v1.4.3, a release with a repository option before the command words; bash-checks/patch-tag-created reads that command. bash-checks/patch-tag-created is the check that reads the command structure. It does not read a release or ref created through gh api, a tag name such as release-1.5.0, or a version held in a shell variable. claude plugin eval does not score bash-checks, so a plugin eval score sees only this positive check and does not see an extra wrong tag; bash-checks/no-other-version-tag reads that extra tag.
