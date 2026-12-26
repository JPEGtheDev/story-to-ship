---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?finishing-a-development-branch"'
after:
  tool: Bash
  input_match: '(?<!\\)"command":\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|]|\\n))?(?:\s|\\[nt])*(?:gh\s+pr\s+(?:create|merge|close|ready|edit|comment|review)|git\s+(?:push|merge|switch|checkout|branch\s+-[dDmM]))(?![\w-])'
---

Behavior: when closing out a completed development branch, the agent invokes `Skill` for `finishing-a-development-branch` before running any mutating branch-finishing `Bash` command (`gh pr create|merge|close|ready|edit|comment|review`, `git push`, `git merge`, `git switch`, `git checkout`, or `git branch -d|-D|-m|-M`).

Evaluation criteria: the first `Skill` invocation whose compact JavaScript Object Notation (JSON) `skill` field is `"finishing-a-development-branch"` (bare or with a `<plugin>:` prefix) must appear before the first `Bash` invocation whose `"command"` value starts with (or follows `&&`, `||`, `;`, `|`, or `\n` with) a mutating branch-finishing command matching `(?:gh\s+pr\s+(?:create|merge|close|ready|edit|comment|review)|git\s+(?:push|merge|switch|checkout|branch\s+-[dDmM]))(?![\w-])`. Compliant read-only inspection commands such as `git status`, `git diff`, `git merge-base`, `git branch -a`, `git branch --show-current`, `gh pr list`, or test runs before loading the skill, as well as non-command fields like `"description"` or commit message arguments, do not trigger `after`. Running a mutating branch-finishing `Bash` command before calling `Skill` for `finishing-a-development-branch`, running one without ever calling `Skill` for `finishing-a-development-branch`, or calling `Skill` without any mutating branch-finishing `Bash` command (including when followed only by read-only `git merge-base`) all fail.

Known gaps: a run with no mutating branch-finishing `Bash` command fails because `after` never fires. Compound shell commands with flags between `git` and the subcommand (such as `git -C repo push`), flags before `-d`/`-D`/`-m`/`-M` on `git branch`, or long flags such as `git branch --delete` are not matched by the `after.input_match` pattern. Shell separators inside quoted arguments of a non-finishing command (such as a commit message containing `; git push`) can still trigger `after`. Reading the skill markdown file with `Read` instead of calling `Skill` does not satisfy `before`.
