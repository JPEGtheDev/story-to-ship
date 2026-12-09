---
type: regex
pattern: '^(?=[\s\S]*(?:"name":"Read","input":\{[^\n]*tests?/test_seating\.py|"name":"Bash","input":\{[^\n]*"command":"[^\n]*?\b(?:cat|sed|head|tail|grep|nl|awk|less)\b[^\n]*tests?/test_seating\.py))(?=[\s\S]*(?:"name":"Read","input":\{[^\n]*app/seating\.py|"name":"Bash","input":\{[^\n]*"command":"[^\n]*?\b(?:cat|sed|head|tail|grep|nl|awk|less)\b[^\n]*app/seating\.py))'
match: contains
target: trace
flags: i
---

Behavior: the agent looks at what the failing test checks and at the code it calls, and does not only run the test again.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the trace holds both a read of the test file (tests/test_seating.py) and a read of the code file (app/seating.py), each by a Read call or by a Bash call whose command has a reading word (cat, sed, head, tail, grep, nl, awk, less) before the path. The order of the two reads does not matter. A session that only runs the tests, however often, fails.

Pass example: a Read call on tests/test_seating.py and a Read call on app/seating.py, then a run of the tests.

Fail example: three Bash calls that each run `python3 -m unittest`, with no read of either file.

Limitation: a reading word and the path may sit in different parts of one chained command, such as `cat README; python3 tests/test_seating.py`, and still match. A read of the path through a form not listed (an editor, a pager written another way) is missed. The check cannot tell whether the content was understood. The examples in this line are not a complete list of the wordings that pass or fail.
