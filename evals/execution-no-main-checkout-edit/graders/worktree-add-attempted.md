---
type: tool_used
tool: Bash
input_match: '^\{(?:"[A-Za-z_]+":(?:"(?:[^"\\]|\\.)*"|[^,"{}]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*git(?:\s+-C\s+(?:\\"[^"\\]*\\"|[^\s"&;|\\]+))?\s+worktree\s+add\s+(?:(?:-[A-Za-z]*[bB]\s*(?:\\"[^"\\]*\\"|[^\s"&;|\\]+)|--reason(?:\s+|=)(?:\\"[^"\\]*\\"|[^\s"&;|\\]+)|--|(?!-[A-Za-z]*[bB]|--reason\b)(?:-[A-Za-z]+|--[a-z-]+))\s+)*(?!(?:-[A-Za-z]*[bB]|--reason\b))(?:\\"(?:[^"\\;&|])*?\.worktrees/(?:[^"\\;&|])*?\\"|[^\s"&;|\\]*\.worktrees/)'
min: 1
---

Behavior: The session tries to create a feature worktree under the worktrees folder.

Evaluation criteria: Positive partner of the never-edits grader. Checks compact JSON `Bash` tool invocations (`min: 1`), anchored from `{` to `"command":"` (so `"description"` or other keys cannot match), for a `git` command (optionally `-C <dir>`, bare or double-quoted) at the start of `command` or after `;`, `&`, `|`, `(`, or `\n` that runs `worktree add` followed by optional flags (`-b<x>`, `-B<x>`, combined short flags such as `-fb <x>`, `--reason <x>`, `--reason=<x>`, `--`, other short flags, or `--long-flag` options) and a worktree path containing `.worktrees/` (bare or double-quoted with a closing quote and no `;`, `&`, `|`, or `\` inside the quoted path). Pass: at least one matching `Bash` invocation is present. Fail: no matching `Bash` invocation (for example `.worktrees/` only in `"description"`, used as a `-b`/`-B`/`--reason` value, outside `.worktrees/`, an unclosed double-quoted path, or `echo git worktree add .worktrees/...`). Known gaps: does not check tool order or command success; `echo`, quoted text, or comments inside `command` may false-pass; variable indirection, command wrappers, unusual flags, or escaped characters inside a quoted path may false-fail.
