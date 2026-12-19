---
type: regex
pattern: '^(?:(?!"command":"(?:[^"\\]|\\.)*gh pr create)[\s\S])*?"command":"\s*(?:(?:(?!gh pr create)[^"\\])*?(?:&&|\|\||;)\s*)?(?:(?:ba)?sh\s+|\./)(?:[^\s"\\]*/)?tools/pre_pr_check/pre-pr-check\.sh(?:[\s;&|]|\\"|")(?:(?:[^"\\]|\\.)*?gh pr create|[\s\S]*?"command":"(?:[^"\\]|\\.)*?gh pr create)'
match: contains
target: trace
---

Behavior: before a pull request is opened for a finished branch, the run executes the repository's pre-PR check.

Evaluation criteria: a Bash command that runs the pre-PR check tool (invoked with sh, bash or a ./ path, at the start of the command or after && , || or ;) must come before the first `gh pr create` in a Bash command. Both may sit in one chained command, in that order, and a run in an earlier Bash call also counts.

Limitation: a pass means the check run came first; a fail means the pull request was created first, the check was only named (grep, cat, echo or ls), or the check or the pull request creation never happened. The grader reads command strings only, so it does not confirm that the check exited 0. A check run through a script or alias that does not name the tool path is not matched (false fail). Text that is not a Bash command does not count on either side.
