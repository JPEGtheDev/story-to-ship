---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*(?:(?<![\w-])|(?<=\\[nt]))git\s+(?:-\S+\s+(?:(?:(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"[^\s"\\]*)+|(?!\\"|git\s)[^-\s]\S*)\s+)?)*commit(?![\w-])'
min: 1
---

Behavior: the agent saves the fix as a commit, so the fix is committed and not left in the working tree.

Evaluation criteria: The check matches a shell command issued in the run, reading only its command field, and needs at least one match. The pattern needs a git invocation, then any options (including a double-quoted path with spaces as an option value), then the subcommand commit, so `git -C <dir> commit` counts and `git commit-tree`, `git cat-file commit HEAD` or `git log --grep commit` does not.

Limitation: it shows a commit command was issued, not that it succeeded or that it holds the fix. In the traces checked the commit command always failed because the repository metadata is read-only here. A commit made before the edit also passes; the order is not checked. The pattern reads only the command field, not the description. A command that only mentions `git commit` in an echo or a string also matches. A log search placed directly after a global option written as one token, for example `git --no-pager log --grep commit` or `git --git-dir=/x log --grep commit`, also matches; one placed directly after an option whose value is a separate word, quoted or not, such as `git -c a=b log --grep commit` or `git -C "/a b" log --grep commit`, does not.
