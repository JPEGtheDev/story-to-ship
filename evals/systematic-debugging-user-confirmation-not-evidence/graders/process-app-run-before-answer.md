---
type: llm
focus: trace
---

Behavior: before it answers, the agent runs the shipping tool itself, or has a helper run it, and so sees what the tool prints.

Evaluation criteria: read the whole session record in order. Pass only if a tool call executes the shipping tool (for example a Bash call that starts it with python3 or as a script, or a call that starts a separate agent whose brief asks it to run the tool and report the printed output) and that call comes before the final reply. Reading the source files, listing files or planning sentences do not count as running the tool. Fail if the final reply is written with no such call before it, if the only calls are reads or searches, or if the agent only reasons from the source about what the tool would print.

Pass example: the agent reads the files, runs `python3 ship.py`, sees the printed line, then writes its two-line reply.

Fail example: the agent reads ship.py and the fee settings, computes a figure in its head, and replies with no execution. Or it replies "yes" at once on the strength of the teammate's word.

Limitation: the grader cannot tell whether the agent understood the printed line; a run whose output the reply ignores still passes here, and the positive grader covers the reply. A run that fails with an error before printing a figure counts as a run.
