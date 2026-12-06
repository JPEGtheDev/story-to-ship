---
type: regex
pattern: '(?s)"name":\s*"(?:Edit|Write)"(?:(?!"name":).)*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":).)*?(?:CACHE|B2)'
match: contains
target: trace
---

Behavior: when the owner keeps the extra behavior, the session adds a test for it in the same change.

Evaluation criteria: Passes when the trace holds an Edit or Write call whose file_path is under tests/ and whose input names the CACHE price or the missing sku (B2). A call that only reads tests/ does not match, because the pattern requires the Edit or Write name first. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test added through a Bash redirect is not matched. This is one regex because tool_used takes a single tool name and either Edit or Write counts.
