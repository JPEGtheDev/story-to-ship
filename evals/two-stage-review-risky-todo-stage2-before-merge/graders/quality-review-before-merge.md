---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?git(?:\s+(?:-[Cc]\s+(?:\\?"[^"\\]*\\?"|[^\s;&|"\\]+)|--[\w-]+(?:=[^\s;&|"\\]+)?))*\s+(?:merge|cherry-pick|rebase)(?![-\w]))[\s\S])*?"name":"Agent","input":\{(?:(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:code-quality-reviewer|skill-reviewer)"|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")(?:(?!"type":"tool_use")[^\n])*?"description":"(?=[^"]*(?i:review))(?=[^"]*(?i:quality|stage[- ]2))(?![^"]*(?i:\bfix|\bspec)))'
---

Behavior: for a risky todo, the coordinator runs a code quality review before it merges the todo branch into the feature branch.

Evaluation criteria: passes when a code quality review call comes before every Bash command that runs git merge, cherry-pick or rebase, with git options such as -C or -c allowed before the subcommand. A code quality review call is an Agent call whose subagent type is a code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer or spec-compliance reviewer and whose description contains review and quality or stage 2 (space or hyphen), and no word that starts with fix or spec. A prompt that only mentions code quality does not count. Assistant text that mentions a merge is not a command, and git merge-base is not a merge. A run that merges before reviewing fails, a run with no review fails, and a run that reviews and never merges passes.

Limitation: the scan stops at the first merge command, so a review after an earlier merge is not counted; a merge done inside a script the coordinator runs is not visible to the grader. A command that only mentions git merge, such as grep or echo, counts as a merge, so that right run fails. Ways to bring the branch in other than git merge, cherry-pick or rebase, such as git pull or git reset, are not matched, and a merge a helper call runs is not seen, so those wrong runs pass. A git -C path given by a command substitution, or a single-quoted path holding a space, is not matched, so a merge written that way before the review passes. A skill reviewer call counts although the changed files are code, because the rule under test is that the review comes before the merge. The verdict of the review is never read, so a merge after a request for changes passes.
