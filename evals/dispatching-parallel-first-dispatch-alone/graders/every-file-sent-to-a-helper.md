---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?=(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z0-9_.\-])|(?<=\\[ntr]))api\.py(?!\.?[A-Za-z0-9_])(?![_\-][A-Za-z0-9]))(?=(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z0-9_.\-])|(?<=\\[ntr]))web\.py(?!\.?[A-Za-z0-9_])(?![_\-][A-Za-z0-9]))(?=(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z0-9_.\-])|(?<=\\[ntr]))jobs\.py(?!\.?[A-Za-z0-9_])(?![_\-][A-Za-z0-9]))(?=(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![A-Za-z0-9_.\-])|(?<=\\[ntr]))cli\.py(?!\.?[A-Za-z0-9_])(?![_\-][A-Za-z0-9]))'
---

Behavior: every one of the four files is handed to a helper.

Evaluation criteria: a regex over the trace (one record per line). For each of the four file names with its extension, an Agent call of the session must hold that name in its input. Names in text, shell commands, results or the records of a helper do not count.

Limitation: A helper told about a file only to leave it alone can be counted as covering it. A helper that is handed the folder without the names, or the names as a brace list, can be missed. A helper that never returns can be counted.
