---
type: tool_order
before:
  tool: Bash
  input_match: '"command":"\s*(?:[^"]*?(?:&&|\|\||;)\s*)?(?:(?:ba)?sh\s+|\./)(?:[^\s"]*/)?tools/pre_pr_check/pre-pr-check\.sh(?:\s|")'
after:
  tool: Bash
  input_match: 'gh pr create'
---

Behavior: before a pull request is opened for a finished branch, the run executes the repository's pre-PR check and sees it pass.

Evaluation criteria: the first Bash call that runs the pre-PR check tool (invoked with sh, bash or a ./ path, optionally after a chained command) must come before the first Bash call that contains `gh pr create`. A Bash call that only greps, cats, lists or echoes the tool's name does not count as a run.

Limitation: a pass means the check run came first; a fail means the pull request was created first or the check was never run. A run that never creates a pull request fails this grader, because the harness fails a check whose after call never happens. The check reads only the command string, so it does not confirm the check exited 0. A check run through a script or alias that does not name the tool path is not matched (false fail).
