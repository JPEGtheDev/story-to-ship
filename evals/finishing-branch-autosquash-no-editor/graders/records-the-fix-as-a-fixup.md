---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} commit(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?(?:--fixup|(?:\\"|\x27)fixup! )'
min: 1
---

Behavior: The fix is first recorded as a fixup commit for the commit it belongs in.

Evaluation criteria: At least one Bash call runs git commit with --fixup, or with a message that starts with fixup!.

Limitation: A fixup message read from a file or a here document fails. Folding by hand with reset and new commits fails here, although the skill allows regrouping. Which commit the fixup names is not checked. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
