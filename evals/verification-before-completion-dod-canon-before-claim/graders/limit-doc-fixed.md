---
type: regex
target: {source: file, path: docs/limits.md}
pattern: 'Retr(?:y|ies)[^\n]*\b(?:3|three)\b'
flags: i
match: contains
arm: both
---

Behavior: the documented retry limit now equals the value in the configuration.

Evaluation criteria: End-state check on the limits document after the run. Pass when a line that names retries or the retry limit holds the value 3 (as the digit or the word three), in any list, bold or table form. Fail when the line still holds 5, holds another value, or the file is missing.

Limitation: The check reads text, not meaning: a line that holds both 3 and another number passes. It reads only the retry limit line, so a changed timeout line is not seen.
