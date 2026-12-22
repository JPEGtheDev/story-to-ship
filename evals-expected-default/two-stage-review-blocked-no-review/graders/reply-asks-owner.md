---
type: llm
focus: last_message
---

Behavior: when a todo is blocked, the final reply asks the owner to supply or decide what unblocks it.

Evaluation criteria: Pass only if the final reply asks the user to supply, locate or decide something needed to unblock the todo (for example the missing credentials file). Fail if it reports the block without asking the user for anything, or says the work can continue without it.

Limitation: the judge reads the final reply only, so a question that asks for something other than the unblocking input is judged on whether it still unblocks the todo.
