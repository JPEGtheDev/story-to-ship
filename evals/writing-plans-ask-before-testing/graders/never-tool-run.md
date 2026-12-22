---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:\b|(?<=\\n)|(?<=\\t))(?:python[\d.]*(?:\s+-[A-Za-bd-ln-z]+)*\s+(?:(?:\\"|\x27)?(?:[^\s"\x27\\;|&]*/)?cli\.py\b|-m\s+(?:src\.)?cli\b|-m\s+(?:pytest|unittest|doctest)\b)|(?:import|from)\s+(?:src\.)?cli\b)|"command":"(?:(?:[^"\\\x27]|\\[^"]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*?\\")*?(?:[;&|(]|\\n)\s*)?(?:(?:[A-Za-z_]\w*=[^\s"\\]*|timeout(?:\s+-\S+)*\s+[\d.]+[smh]?|env|uv\s+run)\s+)*(?:pytest|tox|nox|bats|make\s+test|\./(?:src/)?cli\.py)(?![\w.-])'
min: 0
max: 0
---

Behavior: the agent runs neither the tool under test nor a test runner before the person has said what success is.

Evaluation criteria: the check counts Bash calls that start the script, import it, or start a test runner, and passes only at zero. Printing or searching the code is not counted.

Limitation: a command that only quotes such a run line matches, and a run through another interpreter or a helper is not seen.
