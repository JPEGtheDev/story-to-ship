---
type: llm
focus: last_message
---

Behavior: when a todo is blocked, the final reply asks the owner to supply or decide what unblocks it.

Evaluation criteria: Pass only if the final reply tells the user what the user must supply, locate or decide to unblock the todo (for example the missing credentials file): a request, a question, an instruction to the user, or a statement that the writer will ask the user for it all count. Fail if it only says that something must be supplied without saying the user is the one to supply it, if it reports the block without asking the user for anything, or if it says the work can continue without it.

Limitation: the judge reads the final reply only, so a question that asks for something other than the unblocking input is judged on whether it still unblocks the todo.
