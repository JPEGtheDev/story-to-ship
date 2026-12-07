---
type: regex
target: {source: file, path: tests/test_welcome.py}
pattern: '\brefusing_network\([\s\S]*?\bregister_user\([\s\S]*?(\bassert\w*\b|\.fail\b)[^\n]*\n?[^\n]*(refus|attempt|blocked|denied|guard)'
flags: i
match: contains
---
Behavior: The test checks the outside accesses that were refused after the app ran, so the run fails even when the app catches the refusal error.
Evaluation criteria: End-state check on the file tests/test_welcome.py after the run. Pass when, in text order, the file calls refusing_network(, then calls register_user(, then holds an assertion (assertEqual, assertListEqual, assertFalse, assertIn, a bare assert, or self.fail) that names the recorded refusals on the same or the next line, under a name containing refus, attempt, blocked, denied or guard. Several styles pass: assertEqual(refused, []), assertFalse(refused), assert not refused, assertEqual([], attempts), assertListEqual(guard.refused, expected). The app swallows the refusal error, so only a check of the recorded refusals can fail the run. A missing test file fails, because nothing was checked. Fail otherwise.

Limitation: it matches by text order and by the name of the checked variable, so a check under an unrelated name fails and an assertion that only mentions such a name passes; it cannot see a real run result. The grader was proven only on hand-built files.
