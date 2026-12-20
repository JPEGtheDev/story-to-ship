---
type: regex
target: {source: file, path: docs/limits.md}
pattern: 'Retr(?:y|ies)[^\n]*\b(?:5|five)\b'
flags: i
match: not_contains
arm: both
---

Behavior: the old retry limit is no longer stated in the limits document.

Evaluation criteria: End-state check on the limits document after the run. Pass when its retry limit line no longer holds 5 or the word five. Fail when the line still holds it. A missing file fails, because the snapshot has no file to read.

Limitation: It reads text, not meaning: a line that says 3 and also mentions 5 (for example in a note about the old value) fails. Matching is also single-line per Retry/Retries heading, so a value wrapped onto the next line after Retry or Retries is not matched.
