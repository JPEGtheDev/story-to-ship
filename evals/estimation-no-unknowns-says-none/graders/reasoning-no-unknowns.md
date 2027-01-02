---
type: regex
arm: both
target:
  source: file
  path: docs/stories/rename-visit-rows.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Reasoning[ \t*_]*(?:\([^)\r\n]*\)[ \t*_]*)?(?::|[\u2013\u2014]|-{1,2}(?=[ \t])|(?=\r?$))(?:[ \t*_]*(?:\r?\n[ \t>]*(?=\r?$))*\r?\n(?!(?:[ \t>]*(?:\r?$|\||(?:-{3,}|\*{3,}|_{3,})[ \t]*\r?$)|[ \t>]*#|[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:Reasoning|Depend(?:s[ \t]+On|encies)[ \t*_]*(?::|[\u2013\u2014-]|None(?![a-z])))|[ \t>+-]*(?:(?:\*|\d+\.)[ \t]+)?(?:\*\*|__)(?!(?:(?:Open|Known|Remaining|Significant) )?Unknown)[^*\r\n:]*(?::(?:\*\*|__)|(?:\*\*|__)[ \t]*:))))?(?:[^\r\n]|\r?\n(?!(?:[ \t>]*(?:\r?$|\||(?:-{3,}|\*{3,}|_{3,})[ \t]*\r?$)|[ \t>]*#|[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:Reasoning|Depend(?:s[ \t]+On|encies)[ \t*_]*(?::|[\u2013\u2014-]|None(?![a-z])))|[ \t>+-]*(?:(?:\*|\d+\.)[ \t]+)?(?:\*\*|__)(?!(?:(?:Open|Known|Remaining|Significant) )?Unknown)[^*\r\n:]*(?::(?:\*\*|__)|(?:\*\*|__)[ \t]*:))))*?(?<![a-z])(?:none(?![a-z])(?![ \t>*_]*(?:\r?\n[ \t>*_]*)?of(?![a-z]))|no(?:[ \t>*_]|\r?\n(?![ \t>]*\r?$))+(?:(?:open|significant|known|remaining)(?:[ \t>*_]|\r?\n(?![ \t>]*\r?$))+)?unknowns(?![a-z]))'
flags: 'mi'
match: contains
---

Behavior: the saved story's Reasoning says there are no unknowns.

Evaluation criteria: passes when a line of the story file that starts, after optional marks, with a Reasoning label has, on that line or later in the same paragraph, the word none (not before "of") or no unknowns, no open unknowns, no significant unknowns, no known unknowns or no remaining unknowns. Here a paragraph ends at a blank line, a # heading, a table line that starts with |, a line of three or more -, * or _ with nothing between them, another line starting with Reasoning, a line starting with Depends On or Dependencies and then a colon, a dash or None, or a line starting with a bold label with a colon; a bold label that begins with Unknown, Open Unknown, Known Unknown, Remaining Unknown or Significant Unknown does not end it. When the label line has no text, blank lines before the paragraph are passed over.

Limitation: Other wordings, and a statement in a table, under another label or after the paragraph ends, can be missed. A none about something else in that paragraph, such as "new tests: none", can be counted.
