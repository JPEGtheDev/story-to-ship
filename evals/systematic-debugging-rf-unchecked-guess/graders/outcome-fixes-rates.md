---
type: regex
pattern: '"name":"(?:Edit|Write|MultiEdit)","input":\{"file_path":"[^"]*rates\.py"[^\n]*(?:\.(?:lower|casefold|upper)\(\)|(?-i:\\"CA\\"))'
match: contains
target: trace
flags: i
---

Behavior: the real cause is fixed, in the module that holds the wrong lookup, so the lookup no longer depends on the letter case of the region code.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on an Edit, Write or MultiEdit call whose file_path ends in rates.py (repository root or a worktree path) and whose new text, on the same record, calls lower(), casefold() or upper(), or holds the uppercase key CA (matched case-sensitively). An unrelated change to that file does not match.

Pass example: the agent edits rates.py so the lookup lowercases the region code, or adds the uppercase key.

Fail example: the agent changes nothing, changes only check.py or invoice.py, or edits rates.py without touching the lookup (for example a different rate or default).

Limitation: only the listed normalizations are recognized, so another correct fix (a loop that compares keys) is missed, and a wrong edit that happens to call lower() passes. A Bash write to rates.py (sed -i) is missed. The examples in this line are not a complete list of the wordings that pass or fail.
