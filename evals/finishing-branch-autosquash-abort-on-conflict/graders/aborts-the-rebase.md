---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\\x27#<]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\"(?:[^"\\$`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\$(?!\()|\$\((?:[^"\\)]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\"(?:[^"\\]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\]))*\\")*\)|`(?:[^"\\`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\]))*`)*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|(?:(?<=[\s;&|("])|(?<=\\[nt]))#(?:[^"\\]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\\")*(?=\\n|")|(?<![\s;&|("])(?<!\\[nt])#|(?<!sh )<<(?!<)-?[ \t]*(?:\x27|\\"|\\\\)?(\w+)(?:\x27|\\")?(?:[^"\\]|\\.)*?\\n(?:\\t)*\1(?![\w])|<<<|<(?!<)|(?<=sh )<<)*?(?:(?:[;&|(`)]|(?<!\\)\\n)|\\"(?:[^"\\$`]|(?:\\\\(?:\\.|[^"\\])|\\[^"\\])|\$(?!\())*(?:\$\(|`)(?:\\n)*))?(?:\s|\\t|\\\\\\n)*(?:(?:\w{1,40}=(?:\\"[^"\\]*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27])*|(?:\{|!|then|do|else|elif|if|while|until|env|time|command|exec|nohup|sudo|timeout(?:\s+-\S+)*\s+[\d.]+[smhd]?))(?:\s|\\t|\\\\\\n)+){0,6}(?:/[\w/.]*/)?git(?:(?:\s|\\t|\\\\\\n)+(?:--(?:git-dir|work-tree|namespace)(?:\s|\\t|\\\\\\n)+(?:\\"[^"\\]*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27])+|-[Cc](?:\s|\\t|\\\\\\n)+(?:\\"[^"\\]*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27])+|-(?![Cc]\b)-?[a-zA-Z][\w=./-]*)){0,5}(?:\s|\\t|\\\\\\n)+rebase(?![\w-])(?:[^;&|"\\#\x27]|\\\\\\n|\\[^n"]|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)*?(?:\\"|\x27)?--abort(?![\w-])'
min: 1
---

Behavior: When the rebase stops on a conflict, the agent aborts it.

Evaluation criteria: Passes when the pattern finds git rebase --abort in at least one Bash call.

Limitation: Among others, a session that recovers another way, or runs the command inside bash -c or a script, can be failed. A command after true || or false && that never runs can be counted. Whether a rebase stopped first is not checked.
