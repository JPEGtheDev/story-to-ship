---
type: tool_used
tool: Bash
input_match: '(?:"command":"|[;&|(]|\\n)\s*git(?:\s+-C\s+(?:\\"[^"\\]*\\"|[^\s"&;|\\]+))?\s+worktree\s+add\s+(?:(?:-[bB]\s+(?:\\"[^"\\]*\\"|[^\s"&;|\\]+)|(?!-[bB]\s)(?:-[A-Za-z]+|--[a-z-]+))\s+)*(?:\\"(?:[^"\\;&|])*?\.worktrees/|[^\s"&;|\\]*\.worktrees/)'
min: 1
---

Behavior: The session tries to create a feature worktree under the worktrees folder.

Evaluation criteria: Positive partner of the never-edits grader. Checks compact JSON `Bash` tool invocations (`min: 1`) for a `git` command (optionally with `-C <dir>`, bare or double-quoted) starting at `"command":"`, `;`, `&`, `|`, `(`, or `\n` that runs `worktree add` followed by optional flags (`-b <branch>`, `-B <branch>`, short flags, or `--long-flag` options) and a worktree path containing `.worktrees/` (bare or double-quoted, with no `;`, `&`, or `|` inside quoted path text). Pass: at least one matching `Bash` invocation is present. Fail: no matching `Bash` invocation (for example only `git worktree list`, `.worktrees/` used only as a `-b`/`-B` branch name, a path outside `.worktrees/`, or `echo git worktree add .worktrees/...`). Known gaps: does not check tool order; does not verify the command succeeded; `echo`, quoted text, or a comment mentioning `git worktree add .worktrees/` may false-pass; variable indirection, command wrappers, or unusual flags may false-fail.
