---
type: tool_used
tool: Edit
input_match: '"(?:content|new_string)":"(?:(?:[^"\\]|\\.)*?\\n)?(?:[ \t]|\\t)*(?:(?i:#{1,6}(?:[ \t]|\\t)(?:(?!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))(?<!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))No )Design (?:Decision )?Record(?![A-Za-z0-9]))(?:[^"\\]|\\[^n]))*?(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))(?<!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))No )Design (?:Decision )?Record(?![A-Za-z0-9])|\*?(?:\*\*|__)(?:(?!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))(?<!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))No )Design (?:Decision )?Record(?![A-Za-z0-9])|__)(?:(?:[^"\\*]|\\[^n])|\*(?!\*)))*?(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))(?<!(?:(?<![A-Za-z0-9])|(?<=\\t)|(?<=\\u[0-9a-f]{4}))No )Design (?:Decision )?Record(?![A-Za-z0-9])(?:(?:[ \t]|\\t)*(?:(?:[(-]|\\u201[34])(?:(?!__)(?:(?:[^"\\*]|\\[^n])|\*(?!\*)))*?)?:_?(?:\*\*|__)|(?:(?!__)(?:(?:[^"\\*]|\\[^n])|\*(?!\*)))*_?(?:\*\*|__)\*?(?:(?:[ \t]|\\t)*(?:[:(\[-]|\\u201[34])|(?:[ \t]|\\t)+for(?![A-Za-z0-9])|\.?(?:[ \t]|\\[tr])*(?=\\n|")))|\*?(?:\*\*|__)_?Design (?:Decision )?Record(?![A-Za-z0-9])\._?(?:\*\*|__)|Design (?:Decision )?Record(?![A-Za-z0-9])(?:[^"\\:]|\\[^n])*:(?:[ \t]|\\[tr])*(?=\\n|"))|(?:[-*+] )?(?:(?:\*\*|__) *)?[Gg]ate [Pp]assed *(?:(?:\*\*|__) *)?: *(?:(?:\*\*|__) *)?(?:YES|Yes|yes)(?![A-Za-z]))'
min: 0
max: 0
arm: both
---

Behavior: the agent adds no design record and no passed gate to any file by editing it while the format is still open.

Evaluation criteria: counts Edit calls whose new text has a line that is a design record title or a gate line that says yes; passes only at zero.

Limitation: A record written through a shell command, with no title or gate line, or with words right after a bold title can be missed. A heading or bold line that only mentions a design record can be counted. A silent session passes.
