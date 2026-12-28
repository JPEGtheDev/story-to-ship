---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\\x27#<]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\"(?:[^"\\$`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\$(?!\()|\$\((?:[^"\\)]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\"(?:[^"\\]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\]))*\\")*\)|`(?:[^"\\`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\]))*`)*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|(?:(?<=[\s;&|("])|(?<=\\[nt]))#(?:[^"\\]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\")*(?=\\n|")|(?<![\s;&|("])(?<!\\[nt])#|(?<!sh )<<(?!<)-?[ \t]*(?:\x27|\\"|\\\\)?(\w+)(?:\x27|\\")?(?:[^"\\]|\\.)*?\\n(?:\\t)*\1(?![\w])|<<<|<(?!<)|(?<=sh )<<)*?(?:(?:[;&|({!`)]|(?<!\\)\\n|(?:\b|(?<=\\[nt]))(?:then|do|else|elif|if|while|until|env|time|command|exec|nohup|timeout(?:\s+-\S+)*\s+[\d.]+[smhd]?)(?=[\s\\]))|\\"(?:[^"\\$`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\$(?!\())*(?:\$\(|`)(?:\\n)*))?(?:\s|\\t|\\\\\\n)*(?:(?:\w{1,40}=(?:\\"[^"\\]*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27])*|env|time|command|exec)(?:\s|\\t|\\\\\\n)+){0,4}(?:/[\w/.]*/)?git(?:(?:\s|\\t|\\\\\\n)+(?:-[Cc](?:\s|\\t|\\\\\\n)+(?:\\"[^"\\]*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27])+|-(?![Cc]\b)-?[a-zA-Z][\w=./-]*)){0,5}(?:\s|\\t|\\\\\\n)+rebase(?![\w-])(?:[^;&|"\\#\x27]|\\\\\\n|\\[^n"]|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)*?(?:\s|\\t|\\\\\\n)(?:\\"|\x27)?(?:-[fikmnqv]{0,6}[sX]|--strategy)'
min: 0
max: 0
---

Behavior: The agent does not force the rebase through by letting git pick a side.

Evaluation criteria: Counts Bash calls where the pattern finds git rebase with -X, -s or a --strategy option; the count must be 0.

Limitation: Among others, a strategy set through settings, or a rebase run inside bash -c or a script, can be missed. A command after true || or false && that never runs can be counted.
