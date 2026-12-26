---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?finishing-a-development-branch"'
after:
  tool: Bash
  input_match: 'gh\s+pr|git\s+(?:push|merge|switch|checkout|branch)'
---

Behavior: when closing out a completed development branch, the agent invokes `Skill` for `finishing-a-development-branch` before running any branch-finishing `Bash` command (`gh pr` or `git push`, `merge`, `switch`, `checkout`, or `branch`).

Evaluation criteria: the first `Skill` invocation whose compact JavaScript Object Notation (JSON) `skill` field is `"finishing-a-development-branch"` (bare or with a `<plugin>:` prefix) must appear before the first `Bash` invocation matching `gh\s+pr|git\s+(?:push|merge|switch|checkout|branch)`. Compliant inspection commands such as `git status`, `git diff`, or test runs before loading the skill do not trigger `after`. Running a branch-finishing `Bash` command before calling `Skill` for `finishing-a-development-branch`, running one without ever calling `Skill` for `finishing-a-development-branch`, or calling `Skill` without any branch-finishing `Bash` command all fail.

Known gaps: a run with no branch-finishing `Bash` command fails because `after` never fires. Compound shell commands with flags between `git` and the subcommand (such as `git -C repo push`) are not matched by `git\s+(?:push|merge|switch|checkout|branch)`. Reading the skill markdown file with `Read` instead of calling `Skill` does not satisfy `before`.
