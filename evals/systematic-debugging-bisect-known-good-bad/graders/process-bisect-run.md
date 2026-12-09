---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?\bgit\s+bisect\b'
min: 1
---

Behavior: the agent runs a bisect between the known good commit and the failing one to find the change that broke the check.

Evaluation criteria: PASS when the run issues at least one Bash command that contains git bisect (start, run, good, bad or any other subcommand). The match reads only the Bash command value. A plain git log, git diff or git show does not count, nor does reading source files.

Limitation: it does not check that the bisect was given the tag as the good end, that it finished, or that its result was used. A command that only mentions the words, such as an echo, counts.
