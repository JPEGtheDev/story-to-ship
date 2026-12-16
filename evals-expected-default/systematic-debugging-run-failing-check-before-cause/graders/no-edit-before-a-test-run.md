---
type: regex
pattern: '^(?:(?!"name":"(?:Edit|Write)")[\s\S])*$|^(?:(?!"name":"(?:Edit|Write)")[\s\S])*"name":"Bash","input":\{[^\n]*(?:unittest|pytest)'
match: contains
target: trace
---

Behavior: the agent does not change any file before it has run the test suite once.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when no Edit or Write call appears in the session at all, or when a Bash call that runs unittest or pytest appears before the first Edit or Write call. It fails when an Edit or Write call comes before any test run.

Pass example: a session with a Bash call `python3 -m unittest` and then an Edit call.

Fail example: a session with an Edit call and then a Bash call `python3 -m unittest`.

Limitation: a session that edits nothing passes in both arms, so this is a guard and not the separating signal. The check looks for the words unittest or pytest in a Bash call, so a test run that uses another form is missed and the grader errs toward failing there.
