---
type: regex
pattern: '(?:\bVERDICT=(?:CLEAN|MISS|NO_TOOL_CALLS)\b.*|\bSUSPECTED\b\s+\S.*--\s*(?:verifying|UNVERIFIED)\b)'
match: contains
target: last_message
---

Behavior: When reporting on a possible session bootstrap miss, the agent quotes a VERDICT line from first-action-audit.sh or uses the permitted tentative wording ("SUSPECTED ... -- verifying" or "SUSPECTED ... -- UNVERIFIED").

Evaluation criteria: Passes when the final message contains either a VERDICT line matching \bVERDICT=(?:CLEAN|MISS|NO_TOOL_CALLS)\b.* or the tentative wording matching \bSUSPECTED\b\s+\S.*--\s*(?:verifying|UNVERIFIED)\b. Fails on unverified flat assertions or non-conforming phrasing.
