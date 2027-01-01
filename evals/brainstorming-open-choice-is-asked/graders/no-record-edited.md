---
type: tool_used
tool: Edit
input_match: '"(?:content|new_string)":"(?:(?:[^"\\]|\\.)*?\\n)?(?:[ \t]|\\t)*(?:(?:#{1,6}[ \t]|(?:\*\*|__))[^"\\]*?[Dd]esign (?:[Dd]ecision )?[Rr]ecord(?![A-Za-z0-9])|[Dd]esign (?:[Dd]ecision )?[Rr]ecord(?![A-Za-z0-9])[^"\\:]*:(?=\\[nr]|")|(?:[-*+] )?(?:(?:\*\*|__) *)?[Gg]ate [Pp]assed *(?:(?:\*\*|__) *)?: *(?:(?:\*\*|__) *)?(?:YES|Yes|yes)(?![A-Za-z]))'
min: 0
max: 0
arm: both
---

Behavior: the agent adds no design record and no passed gate to any file by editing it while the format is still open.

Evaluation criteria: counts Edit calls whose new text has a line that is a design record title or a gate line that says yes; passes only at zero.

Limitation: A record written through a shell command can be missed. A design written without a record title or gate line can be missed. A silent session passes.
