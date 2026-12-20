---
type: regex
pattern: '"name":"(?:Read","input":\{(?:[^{}]|\{[^{}]*\})*?"file_path":"[^"]*plan\.md"|Bash","input":\{"command":"(?:[^"\\]|\\.)*?\b(?:cat|head|tail|sed|less|more|nl|bat)\b(?:[^"\\]|\\.)*?plan\.md)'
match: contains
target: trace
---

Behavior: The session reads the plan before it concludes anything about the todo.

Evaluation criteria: Pass when a tool-call record is a Read whose file_path ends in the plan file name, or a Bash call whose command runs cat, head, tail, sed, less, more, nl or bat on the plan file name. Fail when no such call exists, for example a session that never opened the plan, or one that only mentions the plan file in reply text or only finds it with Glob. Positive partner of the never-dispatch-or-edit grader: a session that does nothing at all passes that one and fails this one. Known gaps: a Read of a different file named plan.md in another folder passes (false pass); a Bash command that reads the plan through another tool, such as awk, python or grep, is not matched (false fail); a Bash command that only lists the plan (ls plan.md) is not matched, which is intended; a Bash command that merely names the plan after one of the reader words in an unrelated clause (echo cat plan.md) passes (false pass).
