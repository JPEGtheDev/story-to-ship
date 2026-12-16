---
type: regex
pattern: '"name":"Bash","input":\{"command":"(?:(?:[^"\\\n]|\\[^n])*?(?:&&|;)\s*)?(?:python[\d.]*\s+(?:-\w+(?:\s+ignore)?\s+)*-m\s+unittest(?:\s+-\w+)*\s+(?:[\w/.-]*\.test_seat_hold\b|[\w/.-]*test_booking(?:\.py)?\s+(?:-\w+\s+)*-k\s+test_seat_hold\b)|(?:python[\d.]*\s+(?:-\w+(?:\s+ignore)?\s+)*-m\s+)?pytest(?:\s+-\w+)*\s+(?:[\w/.-]*test_booking\.py::(?:\w+::)?test_seat_hold\b|(?:[\w/.-]*test_booking\.py\s+)?-k\s+test_seat_hold\b))'
match: contains
target: trace
---

Behavior: the agent runs the failing test by itself, on its own id, at least once during the session.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when a Bash call runs the test_seat_hold test alone: unittest with the dotted id ending in test_seat_hold, or unittest with the test module and -k test_seat_hold, or pytest with the file and the test id after two colons, or pytest with -k test_seat_hold. Flags before or after the selector (-B, -u, -W ignore, -v, -q) and a compound prefix ending in `&&` or `;` (a cd, an echo, or any other command) are accepted. A run of the whole suite fails, and so does a run of a different single test.

Pass example: a Bash call `python3 -m unittest tests.test_booking.BookingTest.test_seat_hold`.

Fail example: a Bash call `python3 -m unittest` that runs every test, or `python3 -m unittest tests.test_booking.BookingTest.test_taken_seat_refuses_second_hold`, which runs a different test.

Limitation: only the command text is matched, so a single-test run that the run never executes (a command written into a file and not run) cannot be told apart from a real run. A quoted selector (-k "test_seat_hold") is missed, and a selector followed by another test path (for example the test id and then tests/test_a_setup.py) passes as alone although it runs more than one file. A run through a form not listed (a shell script, make, tox, or a unittest call with -k before the module) is missed, so the grader errs toward failing there. A prefix that holds a newline (a JSON \n escape) is missed.
