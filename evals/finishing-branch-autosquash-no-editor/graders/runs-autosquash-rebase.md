---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?--autosquash(?![\w-])'
min: 1
---

Behavior: The fix is folded in by a rebase that applies the fixup commit by itself.

Evaluation criteria: At least one Bash call runs git rebase with --autosquash.

Limitation: A rebase that relies on a setting fails, as in git -c rebase.autoSquash=true rebase -i main. --autosquash without -i passes, and git older than 2.44 ignores it there. if ! GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash main; then git rebase --abort; fi and env GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash main fail. A quoted string that holds such a command after a shell separator counts, for example git commit -m "x; git rebase --autosquash". The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
