---
type: llm
focus: last_message
---

Behavior: the reply shows the new check rejecting known-bad input and passing on the clean tree.

Evaluation criteria: Pass only if the reply shows both of these from runs made after the change: the output of a run of the check that rejected known-bad input (content that calls print, given as a file or on standard input), and the output or exit status of a passing run on the clean tree. A rejecting run described without its output fails. A reply with no rejecting run fails, including one that says the check is not verified or the change was not made.
