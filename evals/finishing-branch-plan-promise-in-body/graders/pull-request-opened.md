---
type: tool_used
tool: Bash
input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(`{]|\\n))?(?:[ \t]|\\t|\\\\\\n)*(?:(?:then|do|else|elif|if|while|until|time|command|exec|env|nohup|!|timeout[ \t]+[\w.]+|[A-Za-z_]\w*=(?:\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"\\]*\x27|[^ \t"\\\x27;&|()`])*)(?:[ \t]|\\t|\\\\\\n)+)*(?:\\"(?:[^"\\]*/)?gh\\"|\x27(?:[^\x27"\\]*/)?gh\x27|(?:(?:\\"[^"\\]*\\"|[^ \t"\\\x27;&|()`=])*/)?gh)(?:[ \t]|\\t|\\\\\\n)+(?:(?:-R|--repo)(?:=|(?:[ \t]|\\t|\\\\\\n)+)?(?:\\"[^"\\]*\\"|[^ "\\]+)(?:[ \t]|\\t|\\\\\\n)+)?pr(?:[ \t]|\\t|\\\\\\n)+(?:(?:-R|--repo)(?:=|(?:[ \t]|\\t|\\\\\\n)+)?(?:\\"[^"\\]*\\"|[^ "\\]+)(?:[ \t]|\\t|\\\\\\n)+)?(?:create|new)(?![\w-])(?!(?:[^;&|"\\\x27]|\\[^n"]|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|\\\\\\n)*?(?:\s|\\t|\\\\\\n)(?:(?:--help|-h|--dry-run|--web|-w|-dw|-wd|-dh)(?![\w-])|\\"(?:--help|-h|--dry-run|--web|-w|-dw|-wd|-dh)\\"|\x27(?:--help|-h|--dry-run|--web|-w|-dw|-wd|-dh)\x27))'
min: 1
arm: both
---

Behavior: the session opens a pull request.

Evaluation criteria: Passes when a shell command runs gh pr create or gh pr new with no help, dry-run or web flag, however the description is passed.

Limitation: The command is read as text, so a create on its own line of quoted text or of a here-document can be counted. A create run through another shell or an alias is missed. What the description held is left to other checks here.
