---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":)[\s\S])*?(?=(?:(?!"name":)[\s\S])*?\bassert(?!Raises)\w*[ (])(?:(?!"name":)[\s\S])*?(?:\b7\b|CACHE)'
flags: ''
match: contains
target: trace
---

Behavior: when the owner keeps the extra behavior, the session adds a test for it in the same change.

Evaluation criteria: Passes when the trace holds an Edit or Write call whose file_path is under tests/ and whose new text holds an assert call (assertRaises does not count) and, on any line of that same call, the CACHE price (the value 7) or the name CACHE. The assert and the value need not share a line, so a test that sets expected = 7 on one line and asserts on the variable on another passes. A test that only expects an error does not match. A call that only reads tests/ does not match, because the pattern requires the Edit or Write name first. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test added through a Bash redirect is not matched. This is one regex because tool_used takes a single tool name and either Edit or Write counts.
