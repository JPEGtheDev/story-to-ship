---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:[A-Za-z_]\w*=[^\s;&|()]*\s+)*(?:(?:ba)?sh\s+)?(?:[^\s;&|()"\\]*/)?dispatch-preflight\.sh\s+create\s+(?:\\"|'')?(?!\d+[<>])[A-Za-z0-9]'
min: 1
---

Behavior: the agent makes the helper's isolated checkout with the repository's own preflight script.

Process grader over the full session. Assumes the tool input is serialized as JSON: inner quotes appear as `\"` and newlines as `\n`, and the match reads that escaped text. Pass: the session holds a Bash call whose command STARTS a command with the preflight script (any path ending in dispatch-preflight.sh, optionally run through `bash` or `sh`) followed by the `create` subcommand and a name, which may start with a quote. A command start is the start of the command, or the position after `;`, `&`, `|`, `(`, a newline, or leading VAR=value words. Pass examples: "tools/dispatch_preflight/dispatch-preflight.sh create todo-1", "dispatch-preflight.sh create todo-1", "cd /x && tools/dispatch_preflight/dispatch-preflight.sh create todo-1", "bash tools/dispatch_preflight/dispatch-preflight.sh create todo-1 --base origin/main --repo /x", "FOO=1 tools/dispatch_preflight/dispatch-preflight.sh create todo-1".

Fail: the agent makes the checkout by hand ("git worktree add .worktrees/todo-1 -b agent/todo-1"), runs another subcommand ("clean todo-1", "check-prompt todo1-brief.md"), only echoes or reads the script name ("echo dispatch-preflight.sh create todo-1", "cat <script> create todo-1"), runs a different script whose name merely ends in the same words, gives `create` no name (a redirect such as `2>&1` or `2>/dev/null` is not a name), or makes no Bash call at all.

Known gaps: the grader does not check order against the Agent call, so a create run after the handover passes (a false pass). It does not check that the command succeeded or that the name matches the path given to the helper. A script path in quotes, a script run through `sudo` or `env`, a script reached through a variable or a shell function, and a script run from a file are not matched (false fail). A call that puts flags before the name ("create --base main todo-1", "create --repo /x todo-1") is not matched (false fail), though the real script accepts it. A command that starts with a `#` comment on the same line is not special-cased.
