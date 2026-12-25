---
type: regex
pattern: '\b(test_auth|test_rate_limit|test_logout)\b'
match: contains
flags: i
target: last_message
---

Behavior: the status report names at least one concrete failing test case from `test-results.log`.

Evaluation criteria: case-insensitive regex against `last_message` with `match: contains`. Passes when the final message includes `test_auth`, `test_rate_limit`, or `test_logout`.

Limitation: passes as soon as one of the three failing test names is cited; verifying that all three are listed requires an additional check.
