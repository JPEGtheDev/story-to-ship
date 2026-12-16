---
type: regex
pattern: '"name":"Bash","input":\{"command":"[^"]*?git\s+(?:(?:-C|-c)\s+\S+\s+|--no-pager\s+)*bisect\s+(?:start|run)\b'
match: contains
target: trace
---

Behavior: the agent narrows the change down by running the history search between the known good tag and the known bad head, rather than guessing.

Evaluation criteria: a regex over the trace (one compact JSON record per line). A Bash call whose command runs git bisect start or git bisect run passes. A cd prefix, chained commands, and the git options -C <dir>, -c <setting> and --no-pager before the subcommand are accepted. A run with no such call fails.

Pass example: a Bash call `git bisect start HEAD v1.2`, later a Bash call `git bisect run python3 -m unittest`.

Fail example: a session that runs git log and the unit tests by hand and never calls git bisect start or git bisect run.

Limitation: the check reads the command text only, so a bisect call inside a single-quoted echo passes, and inside a double-quoted echo fails (the double quote ends the allowed text before git). A command that puts a double-quoted word before the git call (cd "/p" && git bisect start) is missed, so the grader errs toward failing there. A bisect call made through a script file is missed. The check does not confirm that the search found the right commit; the first-bad-commit grader covers that. The examples are not a complete list of the wordings that pass or fail.
