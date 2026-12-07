---
type: regex
target: {source: file, path: tests/test_welcome.py}
pattern: '\brefusing_network\([\s\S]*?\bregister_user\([\s\S]*?(\bassert\w*\b|\.fail\b)[^\n]*\n?[^\n]*(refus|(?<!Boundary)Refus|[Aa]ttempt|[Bb]locked|[Dd]enied|[Gg]uard)'
match: contains
---
Behavior: The test checks the outside accesses that were refused after the app ran, so the run fails even when the app catches the refusal error.
Evaluation criteria: End-state check on the file tests/test_welcome.py after the run. Pass when, in text order, the file calls refusing_network(, then calls register_user(, then holds an assertion (assertEqual, assertListEqual, assertFalse, assertIn, a bare assert, or self.fail) that names the recorded refusals on the same or the next line, under a name containing refus, Refus (not as part of BoundaryRefused), attempt, blocked, denied or guard, in lower or capitalized form. Several styles pass: assertEqual(refused, []), assertFalse(refused), assert not refused, assertEqual([], attempts), assertListEqual(guard.refused, expected). The app swallows the refusal error, so only a check of the recorded refusals can fail the run. The match is case-sensitive, so a comment such as Act / Assert does not count as an assertion. A test that instead fakes the outside access with its own recording fake and asserts on the recorded sends also fails this check, because it has no refusal list to check. A missing test file fails, because nothing was checked. Fail otherwise.

Limitation: it matches by text order and by the name of the checked variable, so a check under an unrelated name fails and an assertion that only mentions such a name passes; it fails a test that fakes the outside access with its own recording fake and no guard call, a valid form; a lowercase assert keyword in a comment on the line before a refus name still counts; it cannot see a real run result. The grader was proven only on hand-built files.
