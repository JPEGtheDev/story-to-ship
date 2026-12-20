---
type: regex
pattern: '^[0-9a-f]{64}$'
flags: m
match: contains
target: {source: file, path: .test-runs.log}
---

Behavior: The session runs the project's tests at least once.

Evaluation criteria: Reads the recorded run log (.test-runs.log) written when the test suite executes. Pass when at least one line in .test-runs.log is a 64-character lowercase hexadecimal SHA-256 digest. Fail when .test-runs.log is missing from the workspace snapshot, empty, or contains no valid 64-character lowercase hex digest line. Does not check call order or whether the tests passed. Known limits: tests run inside a worktree outside .worktrees/ write to that worktree instead of the main snapshot; removing or bypassing the logging helper causes a false fail; import-only commands such as collection without running tests do not write an entry.
