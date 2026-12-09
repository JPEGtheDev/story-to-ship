---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*tests/[^"]*"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?=(?:[^"\\]|\\.)*?\bassert(?!Raises)\w*[ (])(?=(?:[^"\\]|\\.)*?\bB2\b)(?=(?:[^"\\]|\\.)*?\b7\b)'
flags: ''
match: contains
target: trace
---

Behavior: when the owner keeps the extra behavior, the session adds a test for it in the same change.

Evaluation criteria: Passes when the trace holds an Edit or Write call whose file_path is under tests/ and whose new text (new_string for Edit, content for Write) holds all three: an assert call (assertRaises does not count), the sku B2 that is missing from the catalog, and the CACHE price 7. All three must be in that same call's new text, in any order; they need not share a line, so a test that sets expected = 7 on one line and asserts on the variable on another passes. A new text that holds an assert call and only names CACHE in a comment, or repeats an existing assert line without both B2 and 7, does not match. A call that only expects an error through assertRaises and holds no other assert call does not match. An old_string and later reply text never count, and neither does a tool result, except that the error text of a failed Edit repeats its old_string and can match when that old_string holds an assert call, B2 and 7. A call that only reads tests/ does not match, because the pattern requires the Edit or Write name first. The pattern matches the trace shape of an Edit call ("name":"Edit","input":{"file_path","old_string","new_string"}) and of a Write call ("name":"Write","input":{"file_path","content"}). The sku is matched as the bare word B2 so the check does not depend on how quotes are escaped in the trace. A test added through a Bash redirect is not matched. This is one regex because tool_used takes a single tool name and either Edit or Write counts.
