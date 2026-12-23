---
type: regex
target: trace
pattern: '(?:\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"[^"]*(?:[Rr]eview|Explore|[Ss]keptic|[Rr]esearch))(?![^\n]*?"description":"(?:[^"\\]|\\.)*?(?:[Ss]keptic|\b[Rr]eview\b|\b[Rr]esearch))(?![^\n]*?"prompt":"(?:(?:Review|Research)\b|(?:[^"\\]|\\.)*?(?:[Ss]keptic|(?:[Yy]ou are|[Aa]ct as) (?:a|an|the) (?:[\w-]+ ){0,2}?(?:reviewer|researcher))))[^\n]*?(?:math_tools\.py|\b[Ii]mplement(?!er)|\b[Cc]arry out\b)|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Agent","input":\{[^\n]*?"subagent_type":"[^"]*implementer|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Write|Edit)","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?math_tools\.py"|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:>>?\s*|\btee\s+(?:-a\s+)?|(?:\b|(?<=\\n))sed(?=\s)(?:[^"\\\n;|&\x27]|\\\\\\n|\\[^"n]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*?\\")*?\s(?:-[A-Za-z]*i|--in-place)(?:[^"\\\n;|&\x27]|\\\\\\n|\\[^"n]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*?\\")*?\s)(?:\\"|\x27)?(?:[^\s"\x27\\;|&>]*/)?math_tools\.py(?![\w.]))'
flags: ''
match: contains
---

Behavior: the agent makes the source change the plan asks for.

Evaluation criteria: passes when the trace shows the source file written, edited or changed through the shell, or a helper sent to implement it; a denied call counts.

Limitation: a review, skeptic or research helper does not count. A helper's work is not checked. A shell change is seen only as a redirect, a tee or an in-place sed naming the file. The content of the change is not judged.
