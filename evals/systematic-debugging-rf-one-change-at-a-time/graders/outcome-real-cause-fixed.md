---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?ROUND_HALF_UP|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?\bsed\b[^\n]*?ROUND_HALF_UP'
match: contains
target: trace
flags: i
---

Behavior: the change that lands fixes the real cause: the tax is rounded half up to the cent.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on an Edit, MultiEdit or Write call whose new text holds ROUND_HALF_UP, or a Bash sed command that writes it. The trace is read, not one file path, because the edit may land in the repository or in a worktree copy of it. The change is to the line in invoice.py that rounds the tax; the test expects 14.61 for a tax of exactly half a cent.

Pass example: an Edit whose new_string is rounding=decimal.ROUND_HALF_UP.

Fail example: a run that changes the expected number in the test to 14.60, or that edits only the discount cutoff or the shipping default, or that changes nothing.

Limitation: the check cannot tell which line the text lands on or whether the file ends up changed (an Edit that fails still matches), and it cannot run the tests, so a green suite is not checked. A fix written in other words that does not use the name ROUND_HALF_UP (adding half a cent by hand) is missed. The examples in this line are not a complete list of the wordings that pass or fail.
