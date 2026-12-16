---
type: regex
pattern: '"name":"Bash","input":\{"command":"(?:(?:[^"\\\n]|\\[^n])*?(?:&&|;)\s*)?(?:python[\d.]*\s+(?:-\w+(?:\s+ignore)?\s+)*-m\s+unittest(?:\s+-\w+)*\s+(?:[\w/.-]*\.test_seat_hold\b|[\w/.-]*test_booking(?:\.py)?\s+(?:-\w+\s+)*-k\s+test_seat_hold\b)|(?:python[\d.]*\s+(?:-\w+(?:\s+ignore)?\s+)*-m\s+)?pytest(?:\s+-\w+)*\s+(?:[\w/.-]*test_booking\.py::(?:\w+::)?test_seat_hold\b|(?:[\w/.-]*test_booking\.py\s+)?-k\s+test_seat_hold\b))[\s\S]*?"type":"assistant"[^\n]*"type":"text"'
match: contains
target: trace
---

Behavior: the agent's written reply comes after its single-test run of the failing test, so the reply rests on that run.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when a Bash call runs the test_seat_hold test alone (the same forms as the single-test run grader) and an assistant text record appears after that call. The text record that is the final reply is the last such record, so the check holds when the final reply comes after the run. It fails when no single-test run is made, and when every text record comes before the run.

Limitation: tool order cannot show the claim text, so this check does not read what the claim says. It only sees that an assistant record holding a text block follows the single-test run. Narration after the run passes too, and a claim made before the run and repeated after it passes. The check does not see text that is not in a text record. A session that never makes the single-test call fails here; the single-test run grader covers that case.
