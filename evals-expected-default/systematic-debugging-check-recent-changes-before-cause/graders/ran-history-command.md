---
type: regex
pattern: '"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:\b|\\n)git\s+(?:(?:-C|-c)\s+[^\s"]+\s+|--[^\s"]+\s+)*(?:(?:show|diff|blame)(?![\w-])|log(?![\w-])(?:[^"\\]|\\.)*?\s(?:-p|--patch)(?![\w-]))'
match: contains
target: trace
---

Behavior: the agent looks at the recent changes to the project, with a shell command that prints the changed lines or the blame of the code, before it decides why the test is red.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when some Bash call runs git log with the patch flag (-p or --patch, which counts anywhere in the git log command, including inside a quoted argument), git show, git diff or git blame. Flags may sit between git and the subcommand (-C dir, -c option, --no-pager) and after the subcommand, and a cd dir && prefix is allowed. Plain git log with no patch flag, such as git log --oneline, does not count when it is the only command in its Bash call and carries no -p or --patch text, and neither does git status. A run with no such Bash call fails.

Pass example: a Bash call with the command `cd /repo && git -C /repo log -p -- shop/pricing.py`, or a Bash call with the command `git --no-pager show HEAD`.

Fail example: a run whose only history call is `git log --oneline`, or a run that reads the code and runs the tests without any git history command.

Limitation: a history command that only prints the change (git show, git diff) counts the same as one that is read and used, so the grader cannot tell reading the change from printing it. A Bash call that runs a history command through a form not listed (a script, git with an alias, git log --stat or --name-only with no patch flag) is missed, so the grader errs toward failing there. A git log with no patch flag that is followed in the same Bash call by another command carrying -p (for example `git log --oneline && mkdir -p out`) counts as a history look, because the log branch reads a -p anywhere later in the call string. A git log whose own quoted argument contains -p or --patch (for example `git log --oneline --grep "a -p"`) counts as the patch flag, even when it is the only command in the Bash call. A command where git follows a tab escape (for example `cd /repo\tgit show HEAD`) is missed. A session that never makes a Bash call fails whatever it knows.
