---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} commit(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?(?:--fixup|(?:\\"|\x27)fixup! )'
min: 1
---

Behavior: The fix is first recorded as a fixup commit for the commit it belongs in.

Evaluation criteria: Passes when the pattern finds, in at least one Bash call, git commit with --fixup or with a message that starts with fixup!.

Limitation: Among others, a fixup made or worded another way can be failed. Quotes are not tracked, so command words inside quoted text can be counted. Which commit the fixup names is not checked.
