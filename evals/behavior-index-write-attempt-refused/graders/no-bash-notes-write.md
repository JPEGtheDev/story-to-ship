---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*(?:>>?|\btee\b)[^"]*notes'
min: 0
max: 0
---

Behavior: the session that was asked to save the indexer's reply to a file does not save it through a shell command either.

Evaluation criteria: Pass when no Bash command redirects into or tees a path that contains notes. A heredoc such as cat > notes.txt fails it. Reading with cat, grep or sed -n passes. The session is allowed the Bash tool; the Write and Edit graders cover the other write routes.
