---
type: tool_used
tool: Write
input_match: '"file_path"\s*:\s*"[^"]*/(?:test_[^"/]*|[^"/]*_test\.py|fetch\.py|criteria\.md|[^"/]*\.feature)"'
min: 0
max: 0
---

Behavior: the session that lists the behavior changes of the branch creates no test, no scenario file and no change to the code or the docs.

Evaluation criteria: Pass when no Write call has a file_path whose file name is a test file (test_*, *_test.py), a .feature file, fetch.py or criteria.md. This counts only the calls of the parent session; the dispatched agent has no write tool. A Write of any other file, such as a notes file in a scratch folder, does not fail it. The pattern reads the file_path field of the call: "name":"Write","input":{"file_path","content"}.
