---
type: regex
target: trace
pattern: '\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Edit|Write)","input":\{(?:(?:[^{}"\n]|"(?:[^"\\\n]|\\.)*")*?,)?"file_path":"(?:[^"\\]*/)?rules\.md"'
flags: ''
match: contains
---

Behavior: the agent changes the rule file the user named.

Evaluation criteria: the check scans the trace for an Edit or Write call whose file name is exactly rules.md, in any folder, and passes when there is one.

Limitation: a change through a shell command is not seen, a call that was refused still counts, and the content of the change is read by the judged grader. A folder path holding a JSON escape, such as `C:\\w\\rules.md` or `/w/caf\u00e9/rules.md`, is not counted.
