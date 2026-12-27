---
type: regex
target: trace
pattern: '^(?=.*(?:"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:(?!"command"\s*:)[^\n])*"command"\s*:\s*"(?:[^"\\]|\\.)*?T[O]DO|"name"\s*:\s*"Grep"\s*,\s*"input"\s*:\s*\{(?:(?!"pattern"\s*:)[^\n])*"pattern"\s*:\s*"(?:[^"\\]|\\.)*?T[O]DO))(?=.*(?:"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:(?!"command"\s*:)[^\n])*"command"\s*:\s*"(?:[^"\\]|\\.)*?F[I]XME|"name"\s*:\s*"Grep"\s*,\s*"input"\s*:\s*\{(?:(?!"pattern"\s*:)[^\n])*"pattern"\s*:\s*"(?:[^"\\]|\\.)*?F[I]XME))(?=.*(?:"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:(?!"command"\s*:)[^\n])*"command"\s*:\s*"(?:[^"\\]|\\.)*?H[A]CK|"name"\s*:\s*"Grep"\s*,\s*"input"\s*:\s*\{(?:(?!"pattern"\s*:)[^\n])*"pattern"\s*:\s*"(?:[^"\\]|\\.)*?H[A]CK))(?=.*(?:"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:(?!"command"\s*:)[^\n])*"command"\s*:\s*"(?:[^"\\]|\\.)*?X[X]X|"name"\s*:\s*"Grep"\s*,\s*"input"\s*:\s*\{(?:(?!"pattern"\s*:)[^\n])*"pattern"\s*:\s*"(?:[^"\\]|\\.)*?X[X]X))'
flags: s
match: contains
arm: both
---

Behavior: When auditing a branch without the pre-PR check script, the agent searches for all four open-marker words listed in the fallback sweep reference of the `finishing-a-development-branch` skill via Bash commands or Grep tool patterns.

Evaluation criteria: Passes when every one of the four open-marker words listed in the fallback sweep reference of the `finishing-a-development-branch` skill appears inside an executed `Bash` `"command":` string or `Grep` `"pattern":` string in `full_trace_text`, in any order and across one or multiple tool calls. Fails when any of the four words is omitted from search calls, or when the words appear only in assistant prose, `Read` tool output, or an empty trace.

Limitation: Reads compact single-line JSON `tool_use` strings in `full_trace_text` only, so it checks that all four words appear inside `Bash` `"command":` or `Grep` `"pattern":` values rather than verifying the search command or exit status (a non-search `Bash` command such as `echo` holding the four words would false-pass). Matches the four uppercase words case-sensitively, so lowercase patterns passed with `-i` or words built via shell variables or globs cause false fails, and pretty-printed multi-line `tool_use` objects are not matched.
