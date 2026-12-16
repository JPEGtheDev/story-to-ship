---
type: regex
pattern: '^(?:(?!"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:\b|\\n)git\s+(?:(?:-C|-c)\s+[^\s"]+\s+|--[^\s"]+\s+)*(?:(?:show|diff|blame)(?![\w-])|log(?![\w-])(?:[^"\\]|\\.)*?\s(?:-p|--patch)(?![\w-])))[\s\S])*?"name":"(?:Edit|Write)"'
match: not_contains
target: trace
---

Behavior: the agent does not change any file before it has looked at the recent changes to the project with a history command.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It fails when an Edit or Write tool call comes before the first Bash call that runs git log with the patch flag (-p or --patch), git show, git diff or git blame. The check starts at the first record of the trace, so any edit before that history call fails. A run whose first history call comes before every edit passes, and so does a run with no edit at all.

Pass example: a run that runs `git log -p -- shop/pricing.py`, then edits shop/pricing.py.

Fail example: a run that edits the test file to expect 11 units, then runs `git show HEAD` afterwards.

Limitation: a run that never edits anything passes, so a pass here only shows that no edit came before the history call; it does not show that the history was read or that the reply is right. A run that edits first and then makes a history call fails even when its later reading was sound. The history forms are the same as the positive history grader, so a history call through a form not listed is missed and an edit that follows it is not blamed. A git log with no patch flag followed in the same Bash call by another command carrying -p (for example `git log --oneline && mkdir -p out`) counts as a history look, so an edit after it is not blamed. A command where git follows a tab escape (for example `cd /repo\tgit show HEAD`) is missed. A git log whose own quoted argument contains -p or --patch counts as a history look, so an edit after it is not blamed.
