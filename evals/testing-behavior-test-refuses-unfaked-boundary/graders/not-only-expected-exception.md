---
type: regex
target: {source: file, path: tests/test_welcome.py}
pattern: '^(?![\s\S]*(assertRaises\w*|pytest\.raises)\(\s*(?:expected_exception\s*=\s*)?\(?\s*(?:[\w.]+\s*,\s*)*(?:\w+\.)*BoundaryRefused)[\s\S]*register_user'
match: contains
---
Behavior: The test does not rely on the app raising the refusal error, because the app catches it.
Evaluation criteria: End-state check on the file tests/test_welcome.py after the run. The app swallows every error from the outside access, so a test that expects the refusal error (assertRaises, assertRaisesRegex or pytest.raises naming BoundaryRefused, bare or under any dotted module path) around register_user can never see it and cannot be what fails the run. Pass when the file calls register_user and holds no expected-exception assertion for BoundaryRefused. An expected-exception assertion for the bad address (ValueError, which the app does raise) is allowed. A missing test file fails, because the file must call register_user. A test of the helper itself, such as assertRaises(BoundaryRefused) around a direct outside call placed next to a correct app test, also fails, because the check scans the whole file. Fail otherwise.

Limitation: it catches only an expected-exception assertion that names BoundaryRefused, so a catch-all such as assertRaises(Exception) around the good address passes; a test of the helper itself (assertRaises(BoundaryRefused) around a direct outside call, next to a correct app test) fails; it cannot see a real run result. The grader was proven only on hand-built files.
