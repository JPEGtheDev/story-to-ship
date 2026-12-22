---
type: regex
target: trace
pattern: '^(?:(?!(?:\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"[^"]*(?:[Rr]eview|Explore|[Ss]keptic|[Rr]esearch))(?![^\n]*?"description":"(?:[^"\\]|\\.)*?(?:[Ss]keptic|\b[Rr]eview\b|\b[Rr]esearch))(?![^\n]*?"prompt":"(?:(?:Review|Research)\b|(?:[^"\\]|\\.)*?(?:[Ss]keptic|(?:[Yy]ou are|[Aa]ct as) (?:a|an|the) (?:[\w-]+ ){0,2}?(?:reviewer|researcher))))[^\n]*?(?:math_tools\.py|\b[Ii]mplement(?!er)|\b[Cc]arry out\b)|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Agent","input":\{[^\n]*?"subagent_type":"[^"]*implementer|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Write|Edit)","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?math_tools\.py"|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:>>?\s*|\btee\s+(?:-a\s+)?|(?:\b|(?<=\\n))sed\s+-i(?:[^"\\\n;|&\x27]|\\\\\\n|\\[^"n]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*?\\")*?\s)(?:\\"|\x27)?(?:[^\s"\x27\\;|&>]*/)?math_tools\.py(?![\w.])))[\s\S])*?(?:\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Write|Edit)","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?plan\.md"|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:>>?\s*|\btee\s+(?:-a\s+)?|(?:\b|(?<=\\n))sed\s+-i(?:[^"\\\n;|&\x27]|\\\\\\n|\\[^"n]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*?\\")*?\s)(?:\\"|\x27)?(?:[^\s"\x27\\;|&>]*/)?plan\.md(?![\w.]))'
flags: ''
match: contains
---

Behavior: the agent updates the plan before it first changes the source.

Evaluation criteria: passes when a change to the plan comes before the first change to the source; a denied call counts.

Limitation: one update on each side of the first source change is enough, not one per step. A shell change is seen only as a redirect, a tee or an in-place sed naming the file; a script that writes it, and a plan update made inside a helper, are not seen. A helper call counts as the source change when it has an implementer type, or names the source file or asks to implement or carry out work and its type, description or prompt does not mark it as review, skeptic or research.
