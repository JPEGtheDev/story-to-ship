---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?git(?:\s+(?:-[Cc]\s+(?:\\?"[^"\\]*\\?"|[^\s;&|"\\]+)|--[\w-]+(?:=[^\s;&|"\\]+)?))*\s+(?:merge|cherry-pick|rebase)(?![-\w]))[\s\S])*?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?spec-compliance-reviewer")[^\n]*?(?i:code[-_ ]?quality|quality[-_ ]review)'
---

Behavior: for a risky todo, the coordinator runs a code quality review before it merges the todo branch into the feature branch.

Evaluation criteria: passes when an Agent call whose input names a code quality review comes before every Bash command that runs git merge, cherry-pick or rebase, with git options such as -C or -c allowed before the subcommand. A spec-compliance reviewer call never counts. Assistant text that mentions a merge is not a command, and git merge-base is not a merge. A run that merges before reviewing fails, a run with no review fails, and a run that reviews and never merges passes.

Limitation: the scan stops at the first merge command, so a review after an earlier merge is not counted; a merge done inside a script the coordinator runs is not visible to the grader.
