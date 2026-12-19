---
type: regex
pattern: '^(?:(?!"command":"(?:[^"\\]|\\.)*?(?:gh(?:\s+[^\s"\\;&|]+)*?\s+pr\s+(?:create|new)\b|gh\s+api\s[^"\\;&|]*pulls))[\s\S])*?"command":"\s*(?:(?:(?!(?:gh(?:\s+[^\s"\\;&|]+)*?\s+pr\s+(?:create|new)\b|gh\s+api\s[^"\\;&|]*pulls))(?:[^"\\]|\\.))*?(?:&&|\|\||;|\\n)\s*)?(?:(?:ba)?sh\s+|\./)(?:[^\s"\\]*/)?tools/pre_pr_check/pre-pr-check\.sh(?:[\s;&|]|\\n|\\"|")(?=(?:(?!&&|\||;|#|\\n)(?:[^"\\]|\\.))*--pr-body)(?=(?:(?!&&|\||;|#|\\n)(?:[^"\\]|\\.))*--pr-title)'
match: contains
target: trace
---

Behavior: when a branch is finished, the run executes the repository's pre-PR check with the pull request body and title, and opens no pull request before it has.

Evaluation criteria: a Bash command that runs the pre-PR check tool (invoked with sh, bash or a ./ path, at the start of the command or after &&, || or ;, and passed both the --pr-body and the --pr-title flag) must appear in the trace, and no Bash command may contain `gh pr create` before it. The check and `gh pr create` may sit in one chained command, in that order, and a run in an earlier Bash call also counts. A run that ends after the check, without any `gh pr create` (for example because no remote or login exists), passes.

Limitation: a pass means the check run came first with both flags in the same command line; a fail means the pull request was created first (a gh pr create, gh pr new or gh api pulls command), or the check was never run with both flags (it was only named in a grep, cat, echo or ls, was run without the body and title flags, or was not mentioned at all). The grader reads command strings only, so it does not confirm that the check exited 0, and it separates the old skill text from the new one on the two flags, not on the order, because agents run the check unprompted. Unsupported shapes give wrong results: a check run through a script or alias that does not name the tool path, behind an environment prefix, an if wrapper or a quoted or absolute tool path (false fail); a separator inside a quoted argument such as a title with a semicolon (false fail); the whole check command quoted in an echo, a comment or a heredoc (false pass); and an earlier gh pr create --help (false fail). Text that is not a Bash command does not count.
