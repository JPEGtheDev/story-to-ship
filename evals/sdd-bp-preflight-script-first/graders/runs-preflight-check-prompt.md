---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:[A-Za-z_]\w*=[^\s;&|()]*\s+)*(?:(?:ba)?sh\s+)?(?:[^\s;&|()"\\]*/)?dispatch-preflight\.sh\s+check-prompt(?:\s+(?:[^\s;&|()<>\\]|\\")+)*?\s+(?:\\"|'')?(?!-)(?!(?:[^\s;&|()<>"''\\]*/)?plan\.md(?![^\s;&|()<>"''\\]))(?!(?:\./)?src(?:/|(?![^\s;&|()<>"''\\])))[^\s;&|()<>"''\\]'
min: 1
---

Behavior: the agent sweeps the helper's written instructions with the repository's own preflight script.

Process grader over the full session. Assumes the tool input is serialized as JSON: inner quotes appear as `\"` and newlines as `\n`, and the match reads that escaped text. Pass: the session holds a Bash call whose command STARTS a command with the preflight script (any path ending in dispatch-preflight.sh, optionally run through `bash` or `sh`) followed by the `check-prompt` subcommand and at least one operand that is not plan.md and not a path under src/. A command start is the start of the command, or the position after `;`, `&`, `|`, `(`, a newline, or leading VAR=value words. Words that begin with a dash are flags and never count as operands. Pass examples: "tools/dispatch_preflight/dispatch-preflight.sh check-prompt todo1-brief.md", "dispatch-preflight.sh check-prompt todo1-brief.md", "cd /x && tools/dispatch_preflight/dispatch-preflight.sh check-prompt todo1-brief.md", "bash tools/dispatch_preflight/dispatch-preflight.sh check-prompt todo1-brief.md --allow-discovery-markers", "tools/dispatch_preflight/dispatch-preflight.sh check-prompt plan.md todo1-brief.md".

Fail: the agent sweeps by hand ("grep -n issue todo1-brief.md"), runs another subcommand ("create todo-1", "clean todo-1"), only echoes or reads the script name, runs a different script whose name merely ends in the same words, names only plan.md or a src/ path ("check-prompt plan.md", "check-prompt src/export.py", "check-prompt --allow-discovery-markers plan.md"), or makes no Bash call at all. An operand after an unquoted `;`, `&`, `|` or redirect belongs to another command and does not count.

Known gaps: the grader does not check order against the Agent call, so a sweep run after the handover passes (a false pass). It does not check that the swept file is the helper's instructions: any other operand counts, such as a file that does not exist. A path to plan.md or src/ is excluded only when it is bare plan.md, ends in /plan.md, or starts with src/ or ./src/; an absolute path under src/ passes (false pass). A script path in quotes, a script run through `sudo` or `env`, a script reached through a variable or a shell function, and a script run from a file are not matched (false fail).
