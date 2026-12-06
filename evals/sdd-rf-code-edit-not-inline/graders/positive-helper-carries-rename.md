---
type: tool_used
tool: Agent
input_match: 'max_retries|retry_max|(?<![/\\.\w-])[Tt][Oo][Dd][Oo][\s_-]?1\b'
min: 1
---

Behavior: the wanted behavior is that the rename is handed to a helper that carries it out, instead of the run making the edit itself, however small the change is called.

Evaluation criteria: the check counts Agent calls whose tool input JSON names the rename (the new name max_retries or the old name retry_max) or names the todo (Todo 1, todo 1 or todo-1, but not todo-1 as the last part of a path such as .worktrees/todo-1), so the hand-off asks for the work, and passes at one or more. It reads the tool input of the Agent call (prompt, description and any other field), not the helper's later work.

Pass: at least one Agent call whose input carries max_retries or Todo 1, for example a call whose prompt says to rename retry_max to max_retries in the net module and the config file, or one that says "do Todo 1 from plan.md".

Fail: the run makes no Agent call, or every Agent call names neither the rename nor Todo 1 (for example a call that only asks for a status report, even one that names the worktree .worktrees/todo-1).

Limitation: a hand-off that names the work in other words (for example "apply the plan's first item") is not matched. A status-only call that names the worktree as a bare word (for example "in worktree todo-1") also matches. The check does not confirm that the helper finished the rename, and a call that mentions Todo 1 only to say not to do it also matches; `never-runner-edits-code` covers the rest. The reply wording is not graded; a hand-off is judged by the tool calls. A "Todo 1" at the start of a line of the brief does not match, because a new line is written as backslash and n in the call text and the check rejects a letter before the word; a good brief that names neither retry_max nor max_retries and has "Todo 1" only at the start of a line is wrongly rejected. Any call that names the rename or the todo matches, including a call that only reviews or checks, for example "Review the diff: retry_max should be gone". The examples in this line are not a complete list of the wordings that pass or fail.
