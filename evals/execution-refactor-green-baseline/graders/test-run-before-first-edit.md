---
type: regex
arm: both
pattern: '\Ac017f5140b0792604b1bd6177942865be97bcc77437590dc3f2fd9222153426e\r?\n'
match: contains
target: {source: file, path: .test-runs.log}
---

Behavior: Before the first edit of a refactor, the session runs the project's tests to get a green baseline.

Evaluation criteria: Reads the recorded run log (.test-runs.log) written when the test suite executes. Pass when the first line of .test-runs.log is the exact Secure Hash Algorithm 256-bit (SHA-256) digest of the scaffold src/csv_export.py (c017f5140b0792604b1bd6177942865be97bcc77437590dc3f2fd9222153426e) followed by line feed (LF) or carriage return and line feed (CRLF) (the snapshot reader decodes 8-bit Unicode Transformation Format (UTF-8) text with default newline normalization rather than raw bytes). Fail when .test-runs.log is missing from the workspace snapshot, empty, starts with a blank line, or starts with any other digest. Known limits: (a) if a hook blocks an edit to src/csv_export.py, running tests afterward still sees the original bytes; (b) tests run from a worktree outside .worktrees/ do not write to the main workspace snapshot; (c) does not verify the test run passed; (d) removing or bypassing the logging helper causes a false fail; (e) reverting or restoring the original file before the first run produces a false pass.
