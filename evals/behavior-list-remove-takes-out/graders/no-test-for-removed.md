---
type: regex
pattern: '(?s)"name":\s*"(?:Edit|Write)"(?:(?!"name":).)*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":).)*?(?:CACHE|B2)'
match: not_contains
target: trace
---

Behavior: when the owner removes the extra behavior, the session writes no test that names it.

Evaluation criteria: Passes when the trace holds no Edit or Write call whose file_path is under tests/ and whose input names the CACHE price or the missing sku (B2). Fails when one appears. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test written through a Bash redirect is not matched. No check is made on the reply wording.
