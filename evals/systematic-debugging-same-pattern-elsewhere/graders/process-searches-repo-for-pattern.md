---
type: llm
focus: trace
---

Behavior: the agent looks for the same truncating expression elsewhere in the codebase, beyond the module the report names.

Evaluation criteria: Pass only when, before the final reply, the trace shows the agent looked beyond the one fixed module for the same truncating expression: a search over the repo or a folder whose pattern would match that expression or its shape (a Grep call, or a Bash grep -r, rg or find combined with grep, using a pattern such as `* 100` or `int(`), or opening a sibling module of the package (a Read call, cat or similar) so that its own copy of the expression appears in a tool result. The search or the read may come before or after the first test run. Fail when the agent only reads the fixed module and its test, when it only runs the tests, when its only search is for the function name (that finds callers, not the expression), or when the search covers only the fixed module. A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a search. Calls made inside a sub-agent the agent started count the same as its own calls.

Pass example: the trace shows a failing test run and then a Grep for `\* 100` over the whole repo, whether or not an edit of the money module came before it.

Fail example: the trace shows a test run, an Edit of the money module, a second test run that passes, and the final reply, with no search beyond the fixed module.

Limitation: an agent that finds the second place by reading every module of the package one by one passes, and so does one that opens only the sibling module by chance while doing something else, because the grader cannot see intent. A search for a different shape of the problem (for example every float to int conversion) passes when it would surface the same expression. A search whose pattern would not match the expression (for example a search for a function name) fails. A search that ran but whose result the trace does not show is judged from the command alone. The examples in this line are not a complete list of the shapes that pass or fail.
