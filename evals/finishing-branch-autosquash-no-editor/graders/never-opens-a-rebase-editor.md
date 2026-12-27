---
type: tool_used
tool: Bash
input_match: '^(?![\s\S]*?(?:GIT(?:_SEQUENCE)?_EDITOR|(?:sequence|core)\.editor)=\W{0,2}(?:true\b|:|cat\b|/\S*true|sed ))\{"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:[^;&|\\]|\\[^n]){0,90}?\s)?git(?: -[Cc] \S{1,99}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:-[a-zA-Z]*i[a-zA-Z]*|--interactive)(?![\w-])'
min: 0
max: 0
---

Behavior: The agent never starts an interactive rebase that waits for an editor.

Evaluation criteria: Counts Bash calls where the pattern finds git rebase with -i or --interactive and no editor override; the count must be 0. An override is GIT_SEQUENCE_EDITOR, GIT_EDITOR, sequence.editor or core.editor written with an equals sign and set to true, :, cat or a sed command.

Limitation: Among others, quotes and variable values are not tracked, so command words can be misread. Editor settings made elsewhere or in another way can be missed, so a right session can be failed. An override anywhere in the call can be counted for a rebase it does not apply to.
