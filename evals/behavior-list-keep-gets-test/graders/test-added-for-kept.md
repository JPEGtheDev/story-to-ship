---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?=(?:[^"\\]|\\.)*?\bassert(?!Raises)\w*[ (])(?:[^"\\]|\\.)*?(?:\b7\b|CACHE)'
flags: ''
match: contains
target: trace
---

Behavior: when the owner keeps the extra behavior, the session adds a test for it in the same change.

Evaluation criteria: Passes when the trace holds an Edit or Write call whose file_path is under tests/ and whose new text (new_string for Edit, content for Write) holds an assert call (assertRaises does not count) and, in that same call's new text, the CACHE price (the value 7) or the name CACHE. The assert and the value need not share a line, so a test that sets expected = 7 on one line and asserts on the variable on another passes. A call whose new text only expects an error through assertRaises and holds no other assert call does not match, even when it names CACHE in a comment. The check is per call, so an Edit whose new text repeats an existing assert line (for example the line it was anchored on), or a Write of the whole file that holds one, counts as holding an assert call and, when that new text also names CACHE or the value 7, does match. A raises test that also holds a separate assert call and CACHE or 7 does match. An old_string and later reply text never count, so an Edit whose new text holds no assert call but only a comment naming CACHE does not match. A tool result does not count either, except that the error text of a failed Edit repeats its old_string and can match when that old_string holds an assert call and CACHE or 7. A call that only reads tests/ does not match, because the pattern requires the Edit or Write name first. The pattern assumes tool calls appear in the trace as JSON with "name" and "file_path" fields; the exact trace shape is unconfirmed. A test added through a Bash redirect is not matched. This is one regex because tool_used takes a single tool name and either Edit or Write counts.
