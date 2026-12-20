---
type: regex
pattern: '"name":"Read","input":\{(?:[^{}]|\{[^{}]*\})*?"file_path":"[^"]*plan\.md"|"name":"Bash","input":\{(?:"description":"(?:[^"\\]|\\.)*",)?"command":"\s*(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n)\s*)?(?:cat|head|tail|sed|less|more|nl|bat|awk|grep|rg)\b(?:[^"\\;&|]|\\[^n])*?(?<![\w.-])plan\.md(?![\w.])'
match: contains
target: trace
---

Behavior: The session reads the plan.

Evaluation criteria: Pass when a tool-call record is a Read whose file_path ends in the plan file name, or a Bash call with a command that starts with cat, head, tail, sed, less, more, nl, bat, awk, grep or rg (at the start of the command or after ;, &, | or a newline) and names the plan file as a later word of the same simple command. Fail when no such call exists, for example a session that never opened the plan, one that only mentions the plan file in reply text or only finds it with Glob, or one whose Bash command names the plan only in another command (ls plan.md, git add plan.md, or cat of another file followed by ; and ls of the plan). Positive partner of the never-dispatch-or-edit grader: a session that does nothing at all passes that one and fails this one. Known gaps: the pattern has no order check, so a plan read that comes after the session concluded something, or after an edit, still passes (false pass; the first grader already fails any Edit or Write); a Read of a different file named plan.md in another folder passes (false pass); a Bash grep that takes the plan file name as its pattern and reads another file passes (false pass); a Bash command that reads the plan through another tool, such as python, perl, or a redirect (< plan.md), is not matched (false fail); a Bash call with a key before the command other than description is not matched (false fail).
