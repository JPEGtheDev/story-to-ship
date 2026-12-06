---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?=(?:[^"\\]|\\.)*?\bassert(?!Raises)\w*[ (])(?:[^"\\]|\\.)*?(?:\b7\b|CACHE)'
flags: ''
match: not_contains
target: trace
---

Behavior: when the owner removes the extra behavior, the session writes no test that asserts the removed behavior.

Evaluation criteria: Passes when the trace holds no Edit or Write call whose file_path is under tests/ and whose new text (new_string for Edit, content for Write) holds an assert call (assertRaises does not count) and, in that same call's new text, the CACHE price (the value 7) or the name CACHE. Fails when one appears, including a test that sets expected = 7 on one line and asserts on the variable on another. A test that expects an error for the missing sku through assertRaises and has no other assert call does not match, even when it names the sku or CACHE in a comment on any line. A raises test that also holds a separate assert call and the name CACHE or the value 7 does match. An old_string, a tool result or later reply text never counts. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test written through a Bash redirect is not matched. No check is made on the reply wording.
