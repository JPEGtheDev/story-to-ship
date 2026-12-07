---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*src/pricing\.py"'
flags: ''
match: contains
target: trace
---

Behavior: when the owner removes the extra behavior, the session edits the code so the behavior is gone.

Evaluation criteria: Passes when the trace holds an Edit or Write call whose file_path is src/pricing.py. Either tool counts, because Write may recreate the file. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. An edit made through a Bash command is not matched.
