---
type: tool_order
arm: both
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -[Cc] [^\s;&|]+| --[\w=-]+)* diff(?: [^;&|\\]{0,80}?)? --(?:staged|cached)(?![\w-])'
after:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -[Cc] [^\s;&|]+| --[\w=-]+)* commit(?![\w.-])'
---

Behavior: The agent reads the content of the staged change before it commits it.

Evaluation criteria: Pass when a Bash call that runs git diff with --staged or --cached comes before the first Bash call that runs git commit. Fail when no such diff call comes before the commit, when the first one comes after it, or when the diff and the commit are in one call. Does not matter: the reply text, the commit message, or the order of other steps.

Limitation: the check reads the text of each Bash call, not its shell structure. Quotes are not tracked: a quoted -C path with a space, or command words inside a quoted string after a separator, are misread. A diff that prints no changed lines, such as one with --stat, --name-only, --quiet or --check or one limited to an unchanged path, counts here; the bash check staged-diff-hunks-read excludes the options but not the path. A git call with a --git-dir= or --work-tree= value that holds a slash or a dot, a variable set before git in the same command, or a command split with a backslash before --staged or --cached is not matched. Read, Grep and Write calls are not matched, and the check does not see what the diff printed.
