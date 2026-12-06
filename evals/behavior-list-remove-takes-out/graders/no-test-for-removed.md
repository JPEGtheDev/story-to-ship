---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":)[\s\S])*?\bassert\w*[ (](?:[^\\]|\\"){0,80}?(?:\b7\b|CACHE)'
flags: ''
match: not_contains
target: trace
---

Behavior: when the owner removes the extra behavior, the session writes no test that asserts the removed behavior.

Evaluation criteria: Passes when the trace holds no Edit or Write call whose file_path is under tests/ and whose new text has an assert call on the same line that holds the CACHE price (the value 7) or the name CACHE. Fails when one appears. A test that expects an error for the missing sku does not match, even when it names the sku or CACHE in a comment. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test written through a Bash redirect is not matched. No check is made on the reply wording.
