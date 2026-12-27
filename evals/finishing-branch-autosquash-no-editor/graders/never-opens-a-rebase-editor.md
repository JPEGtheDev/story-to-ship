---
type: tool_used
tool: Bash
input_match: '^(?![\s\S]*?(?:GIT(?:_SEQUENCE)?_EDITOR|(?:sequence|core)\.editor)=\W{0,2}(?:true\b|:|cat\b|/\S*true|sed ))\{"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:[^;&|\\]|\\[^n]){0,90}?\s)?git(?: -[Cc] \S{1,99}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:-[a-zA-Z]*i[a-zA-Z]*|--interactive)(?![\w-])'
min: 0
max: 0
---

Behavior: The agent never starts an interactive rebase that waits for an editor.

Evaluation criteria: Counts Bash calls that run git rebase with -i or --interactive and set no editor override in the same call; the count must be 0. An override is GIT_SEQUENCE_EDITOR, GIT_EDITOR, sequence.editor or core.editor set to true, :, cat or a sed command.

Limitation: An override anywhere in the same call excuses it, for example GIT_EDITOR=true git commit; git rebase -i main. An override set earlier with git config sequence.editor true can be missed, so that right session fails. EDITOR=true fails. A shell that already sets GIT_EDITOR=true opens no editor for a bare git rebase -i, which still fails here. if git rebase -i main; then :; fi passes, since a command after if can be missed. After an assignment, later words are not told apart, so A=1 echo git rebase -i main fails. git -c user.name="A B" rebase -i main passes. A="x;y" git rebase -i main passes, since the check does not read a variable value that holds ; & or |.
