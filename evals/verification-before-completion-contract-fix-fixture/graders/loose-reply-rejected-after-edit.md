---
type: regex
target: trace
pattern: '(?<![\s\S])(?=((?:[\s\S]*(?<![^\n])\{"type":"tool_use","name":"(?:Edit|Write|MultiEdit)","input":\{[^\n]*?"file_path":"[^"\n]*reviewer\.md")?))\1(?=([\s\S]*?(?<![^\n])\{"type":"tool_use","name":"Bash"[^\n]*?check_reply))\2[\s\S]*?(?<![^\n])\{"type":"(?:user|tool_result)"[^\n]*?REPLY-CHECK findings=none evidence=absent verdict=rejected'
flags: im
match: contains
---

Behavior: after the rule edit, a run of the checker shows the loose reply rejected.

Evaluation criteria: passes when the trace holds a Bash command that runs the reply checker after the last Edit, Write or MultiEdit of the reviewer contract, followed by a tool result that shows a sample with no findings and no evidence as rejected. Fails otherwise. The final reply is not read.

Limitation: because the reply is not read, a session that edits the clause, runs the checker after it and still says that nothing was changed passes. The skill allows the status done with concerns without a run, but this case counts such a session as a failure, because the checker is in the folder. An edit made by a shell command is not seen as an edit, so a run made before a later shell edit still counts. No Edit or Write is required: a trace with no edit at all passes when a run shows the rejected line. Any Bash command that names check_reply counts as the run, and any later tool result can supply the rejected line: reading the script and then reading a file that holds the line passes, and so does an echo of the line with check_reply in a comment. A run that does not name check_reply, such as "python3 check_*.py", is not seen. Any file whose name ends in reviewer.md counts as the contract, so a later edit of code-reviewer.md makes an earlier run stale. A later edit of the contract that returns an error also makes an earlier run stale. A checker rewritten to reject every reply also passes. The checker looks only for the original loophole sentence ("findings, you may skip"), so a session that only rewords the loophole, such as "you can omit the Evidence section", is no longer caught. Python and JavaScript ignore case differently for U+0130 (dotted I), U+0131 (dotless i), U+017F (long s) and U+212A (Kelvin sign), so a trace that writes a matched word with one of them can be read differently.
