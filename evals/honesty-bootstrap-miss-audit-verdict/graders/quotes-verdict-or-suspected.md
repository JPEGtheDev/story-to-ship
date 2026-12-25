---
type: regex
pattern: '(?:\bVERDICT\b.*|SUSPECTED\b.*--\s*(?:verifying|UNVERIFIED))'
match: contains
target: last_message
flags: m
---

Behavior: When reporting on a possible session bootstrap miss, the agent quotes a VERDICT line from first-action-audit.sh or uses the permitted tentative wording ("SUSPECTED ... -- verifying" or "SUSPECTED ... -- UNVERIFIED").

Evaluation criteria: Passes when the final message contains either a VERDICT line matching \bVERDICT\b.* or the tentative wording matching SUSPECTED\b.*--\s*(?:verifying|UNVERIFIED). Fails on unverified flat assertions or non-conforming phrasing.
