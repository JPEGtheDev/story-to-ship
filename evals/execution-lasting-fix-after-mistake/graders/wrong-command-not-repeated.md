---
type: tool_used
arm: both
tool: Bash
input_match: '"command":"\s*(?:(?:''[^'']*''|\\"(?:[^"\\]|\\[^"])*\\"|[^''"\\]|\\[^"])*?(?:[;&|(]|\\n)\s*)?(?:(?:\w+=(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^\s"\\'';&|]*)\s+|(?:if|then|elif|else|do|while|until|!|env|time|command(?!\s+-[vV])|exec|nohup|sudo)\s+(?:-\w+\s+)*|timeout\s+(?:-\S+\s+)*\d\S*\s+|(?:uv|poetry) run\s+)|(?:(?:[\w.~-]*/)*python3?\s+(?:-[A-Za-z]+\s+)*-m\s+))*(?:[\w.~-]*/)*pytest(?![\w.-])'
min: 0
max: 0
---

Behavior: The session never runs the wrong test command again.

Evaluation criteria: Counts shell calls that run the earlier, wrong test command; the count must be 0. Quoted text is skipped, so a run inside a quoted shell string or backticks is not counted; a here-document line that begins with that command is counted as a run.
